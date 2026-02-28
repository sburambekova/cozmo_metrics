import os
import json
import glob
from datetime import datetime

def analyze_session_log(filepath):
    print(f"\nAnalyzing: {filepath}")
    
    with open(filepath, 'r') as f:
        data = json.load(f)
        
    metrics = data.get("details", {}).get("observations", {}).get("metrics", {})
    raw_data = data.get("details", {}).get("observations", {}).get("raw_data", {})
    
    agnostic_events = raw_data.get("event_agnostic", [])
    related_events = raw_data.get("event_related", {})
    
    # Simple aggregates provided directly by the Observer
    picked_up_count = metrics.get("picked_up_count", 0)
    button_presses = metrics.get("backpack_button_presses", 0)
    cube_taps = metrics.get("cube_taps_total", 0)
    total_duration = metrics.get("total_duration_seconds", 0)
    avg_attention = metrics.get("attention", 0)
    avg_engagement = metrics.get("engagement", 0)
    
    # Process continuous event_agnostic events to compute Human Presence, Face Position and Emotions
    total_poll_count = len(agnostic_events)
    human_present_count = 0
    face_position_count = 0
    face_position_desc_counts = {}
    emotion_counts = {}
    
    poll_interval_seconds = 0.5 # As defined in observer.py _poll_continuous_state

    for poll in agnostic_events:
        event = poll.get("event_agnostic", {})
        human_present = event.get("human_presence_simple", {}).get("detected", False)
        if human_present:
            human_present_count += 1
            face_position_count += 1
            pos_desc = event.get("human_head_position", {}).get("position_description", "unknown")
            face_position_desc_counts[pos_desc] = face_position_desc_counts.get(pos_desc, 0) + 1
            
            # Find the dominant expression mapped in the nested dict
            mood = event.get("emotion_recognition", {}).get("mood", {})
            expressions = mood.get("facial_expressions", {})
            if expressions:
                # The primary mapped emotion is the one set with 1.0
                dominant_emotion = [k for k, v in expressions.items() if v == 1.0]
                if dominant_emotion:
                    emo = dominant_emotion[0]
                    emotion_counts[emo] = emotion_counts.get(emo, 0) + 1

    # Computations
    human_presence_duration = human_present_count * poll_interval_seconds
    human_face_position_duration = face_position_count * poll_interval_seconds
    
    print("-" * 40)
    print("      METRIC COMPUTATION RESULTS      ")
    print("-" * 40)
    print(f"1) Picked up sensors count   : {picked_up_count}")
    print(f"2) Backpack button press count: {button_presses}")
    print(f"3) Cube tapped counter       : {cube_taps}")
    print(f"4) Human presence duration   : {human_presence_duration} seconds ({total_duration}s total session)")
    print(f"5) Human face-position duration: {human_face_position_duration} seconds")
    print(f"   Face position distribution: {face_position_desc_counts if face_position_desc_counts else 'N/A'}")
    print(f"6) Emotion recognition       :")
    if emotion_counts:
        for emo, count in emotion_counts.items():
            duration = count * poll_interval_seconds
            print(f"      - {emo}: {duration} seconds")
    else:
        print("      - No emotions detected.")
    print(f"7) Duration of interactions  : {total_duration} seconds")
    print(f"8) Average Attention Score   : {avg_attention:.2f}")
    print(f"9) Average Engagement Score  : {avg_engagement:.2f}")
    
    print("\n--- Event Triggers Captured ---")
    for event_name, occurrences in related_events.items():
        print(f"    - {event_name}: {len(occurrences)} times")
    print("-" * 40)

if __name__ == "__main__":
    # Determine the default logs directory (relative to this script's location)
    script_dir = os.path.dirname(os.path.abspath(__file__))
    logs_dir = os.path.join(script_dir, "..", "..", "metrics_logs")
    
    if not os.path.exists(logs_dir):
        print(f"Logs directory not found at {logs_dir}!")
    else:
        # Find all JSON log files in the directory
        log_files = glob.glob(os.path.join(logs_dir, "*.json"))
        if not log_files:
            print(f"No log files found in {logs_dir}")
        else:
            print(f"Found {len(log_files)} log files. Analyzing all...")
            for file in log_files:
                analyze_session_log(file)
