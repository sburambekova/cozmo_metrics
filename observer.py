import cozmo
from cozmo.util import degrees
import threading
import time
import json
import socket
import uuid
import os
from datetime import datetime

class CozmoObserver:
    def __init__(self, script_path="interaction_script.py", output_dir="metrics_logs"):
        self.lock = threading.Lock()
        
        # Session Metadata
        self.session_id = str(uuid.uuid4())
        self.script_path = script_path
        self.output_dir = output_dir
        self.ip_address = socket.gethostbyname(socket.gethostname())
        self.start_time = None

        # Ensure output directory exists
        if not os.path.exists(self.output_dir):
            os.makedirs(self.output_dir)

        # Event histories matching the new JSON schema
        self.event_agnostic_history = []
        self.event_related_history = {
            "pickedUpDetected": [],
            "backpackButtonPressed": [],
            "cubeTapped": [],
            "faceAppeared": [],
            "faceDisappeared": []
        }

        # Easy Metrics Counters
        self.picked_up_count = 0
        self.button_press_count = 0
        self.cube_tap_count = 0

        # State trackers
        self.currently_observed_faces = set()
        self.latest_emotions = {}
        self.latest_face_positions = {}
        self._last_is_picked_up = False
        self._button_pressed_since_last_poll = False
        self._robot_ref = None

    def start(self, robot: cozmo.robot.Robot):
        """Initializes the start time and SDK event listeners."""
        self.start_time = time.time()
        self._robot_ref = robot
        self._last_is_picked_up = bool(getattr(robot, "is_picked_up", False))
        
        robot.world.game_engine_update_on = True
        if hasattr(robot, "enable_facial_expression_estimation"):
            robot.enable_facial_expression_estimation(True)
        
        # Pickup changes are derived from state updates for broader SDK compatibility.
        robot.add_event_handler(cozmo.robot.EvtRobotStateUpdated, self._on_robot_state_updated)

        if hasattr(cozmo.robot, "EvtBackpackButtonPressed"):
            robot.add_event_handler(cozmo.robot.EvtBackpackButtonPressed, self._on_button_pressed)
        else:
            print("[Observer] Backpack button event not available in this Cozmo SDK version.")

        robot.add_event_handler(cozmo.objects.EvtObjectTapped, self._on_cube_tapped)
        
        robot.world.add_event_handler(cozmo.faces.EvtFaceAppeared, self._on_face_appeared)
        robot.world.add_event_handler(cozmo.faces.EvtFaceDisappeared, self._on_face_disappeared)
        robot.world.add_event_handler(cozmo.faces.EvtFaceObserved, self._on_face_observed)

        self.running = True
        self.poll_thread = threading.Thread(target=self._poll_continuous_state, args=(robot,), daemon=True)
        self.poll_thread.start()

        print(f"[Observer] Monitoring started for session: {self.session_id}")

    def _on_robot_state_updated(self, evt, **kwargs):
        robot = kwargs.get("robot") or getattr(evt, "robot", None) or self._robot_ref
        if robot is None:
            return

        is_picked_up_now = bool(getattr(robot, "is_picked_up", False))
        if is_picked_up_now and not self._last_is_picked_up:
            with self.lock:
                self.picked_up_count += 1
                self.event_related_history["pickedUpDetected"].append({"timestamp": datetime.now().isoformat()})
        self._last_is_picked_up = is_picked_up_now

    def _on_button_pressed(self, evt, **kwargs):
        with self.lock:
            self.button_press_count += 1
            self._button_pressed_since_last_poll = True
            self.event_related_history["backpackButtonPressed"].append({"timestamp": datetime.now().isoformat()})

    def _on_cube_tapped(self, evt, obj, **kwargs):
        with self.lock:
            self.cube_tap_count += 1
            self.event_related_history["cubeTapped"].append({
                "timestamp": datetime.now().isoformat(),
                "cube_id": getattr(obj, 'object_id', 'unknown')
            })

    def _on_face_appeared(self, evt, face, **kwargs):
        with self.lock:
            self.currently_observed_faces.add(face.face_id)
            self.event_related_history["faceAppeared"].append({
                "timestamp": datetime.now().isoformat(),
                "face_id": face.face_id
            })

    def _on_face_disappeared(self, evt, face, **kwargs):
        with self.lock:
            if face.face_id in self.currently_observed_faces:
                self.currently_observed_faces.remove(face.face_id)
            self.latest_face_positions.pop(face.face_id, None)
            self.latest_emotions.pop(face.face_id, None)
            self.event_related_history["faceDisappeared"].append({
                "timestamp": datetime.now().isoformat(),
                "face_id": face.face_id
            })

    def _on_face_observed(self, evt, face, **kwargs):
        # SDK-compatible expression handling: expression is a string in this SDK.
        sdk_expression = (getattr(face, "expression", "") or "").lower()
        expression_map = {
            getattr(cozmo.faces, "FACIAL_EXPRESSION_HAPPY", "happy"): "Happiness",
            getattr(cozmo.faces, "FACIAL_EXPRESSION_SURPRISED", "surprised"): "Surprise",
            getattr(cozmo.faces, "FACIAL_EXPRESSION_ANGRY", "angry"): "Anger",
            getattr(cozmo.faces, "FACIAL_EXPRESSION_SAD", "sad"): "Sadness",
            getattr(cozmo.faces, "FACIAL_EXPRESSION_NEUTRAL", "neutral"): "Neutral",
            getattr(cozmo.faces, "FACIAL_EXPRESSION_UNKNOWN", "unknown"): "Neutral",
        }
        emotion_str = expression_map.get(sdk_expression, "Neutral")

        pose = getattr(face, "pose", None)
        pos_obj = getattr(pose, "position", None)
        x = float(getattr(pos_obj, "x", 0.0))
        y = float(getattr(pos_obj, "y", 0.0))
        z = float(getattr(pos_obj, "z", 0.0))

        if x < -40:
            position_desc = "left"
        elif x > 40:
            position_desc = "right"
        else:
            position_desc = "center"

        if z <= 0:
            zone = 0
        elif z < 250:
            zone = 1
        elif z < 500:
            zone = 2
        else:
            zone = 3
            
        with self.lock:
            self.latest_emotions[face.face_id] = emotion_str
            self.latest_face_positions[face.face_id] = {
                "pos": [x, y, z],
                "position_description": position_desc,
                "engagement_zone": zone
            }

    def _poll_continuous_state(self, robot):
        while self.running:
            with self.lock:
                timestamp = datetime.now().isoformat()
                picked_up_now = bool(getattr(robot, "is_picked_up", False))
                button_pressed_now = self._button_pressed_since_last_poll
                self._button_pressed_since_last_poll = False
                human_present = len(self.currently_observed_faces) > 0
                
                dominant_emotion = "Neutral"
                pos = [0.0, 0.0, 0.0]
                position_desc = "none"
                zone = 0
                if human_present:
                    first_face_id = next(iter(self.currently_observed_faces))
                    dominant_emotion = self.latest_emotions.get(first_face_id, "Neutral")
                    face_position = self.latest_face_positions.get(first_face_id, {})
                    pos = face_position.get("pos", [0.0, 0.0, 0.0])
                    position_desc = face_position.get("position_description", "center")
                    zone = face_position.get("engagement_zone", 1)

                # Mapping emotion to schema floats
                mapping = {"Happiness": 0.8, "Surprise": 0.5, "Neutral": 0.0, "Sadness": -0.5, "Anger": -0.8}
                valence_val = mapping.get(dominant_emotion, 0.0)
                attention_val = 1.0 if human_present else 0.0
                smile_val = 1.0 if dominant_emotion == "Happiness" else 0.0

                mood = {
                    "valence": {"value": valence_val, "confidence": 1.0},
                    "attention": {"value": attention_val, "confidence": 1.0},
                    "smile": {"value": smile_val, "confidence": 1.0},
                    "facial_expressions": {dominant_emotion: 1.0}
                }

                self.event_agnostic_history.append({
                    "timestamp": timestamp,
                    "event_agnostic": {
                        "robot_state": {
                            "picked_up": picked_up_now
                        },
                        "button_state": {
                            "button_pressed": button_pressed_now
                        },
                        "human_presence_simple": {
                            "detected": human_present
                        },
                        "human_head_position": {
                            "human_present": human_present,
                            "person_position": pos,
                            "position_description": position_desc,
                            "engagement_zone": zone
                        },
                        "emotion_recognition": {
                            "present": human_present,
                            "mood": mood if human_present else {
                                "valence": {"value": 0.0, "confidence": 0.0},
                                "attention": {"value": 0.0, "confidence": 0.0},
                                "smile": {"value": 0.0, "confidence": 0.0}
                            }
                        }
                    }
                })
            
            time.sleep(0.5)

    def stop(self):
        self.running = False
        if hasattr(self, 'poll_thread'):
            self.poll_thread.join(timeout=1.0)

    def save_session(self, status="completed"):
        self.stop()
        with self.lock:
            duration = round(time.time() - self.start_time, 2) if self.start_time else 0
            
            # Compute top level metrics summary
            avg_attention = 0.0
            human_presence_duration_seconds = 0.0
            face_position_samples = 0
            if self.event_agnostic_history:
                attentions = []
                for e in self.event_agnostic_history:
                    event = e.get("event_agnostic", {})
                    mood = event.get("emotion_recognition", {}).get("mood", {})
                    attentions.append(mood.get("attention", {}).get("value", 0.0))
                    if event.get("human_presence_simple", {}).get("detected", False):
                        human_presence_duration_seconds += 0.5
                    if event.get("human_head_position", {}).get("human_present", False):
                        face_position_samples += 1
                avg_attention = sum(attentions) / len(attentions)
            avg_engagement = avg_attention

            report = {
                "id": self.session_id,
                "status": status,
                "details": {
                    "script_path": self.script_path,
                    "ip": self.ip_address,
                    "start_time": datetime.fromtimestamp(self.start_time).isoformat() if self.start_time else None,
                    "end_time": datetime.now().isoformat(),
                    "observations": {
                        "metrics": {
                            "attention": avg_attention,
                            "engagement": avg_engagement,
                            "picked_up_count": self.picked_up_count,
                            "backpack_button_presses": self.button_press_count,
                            "cube_taps_total": self.cube_tap_count,
                            "human_presence_duration_seconds": human_presence_duration_seconds,
                            "human_face_position_samples": face_position_samples,
                            "total_duration_seconds": duration
                        },
                        "raw_data": {
                            "event_agnostic": self.event_agnostic_history,
                            "event_related": { k: v for k, v in self.event_related_history.items() if len(v) > 0 }
                        }
                    }
                }
            }
            
            filename = f"session_{self.session_id[:8]}.json"
            filepath = os.path.join(self.output_dir, filename)
            
            with open(filepath, 'w') as f:
                json.dump(report, f, indent=4)
            
            print(f"\n[Observer] Data saved to {filepath}")
