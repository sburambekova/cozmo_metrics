import cozmo
import time

try:
    # Local project layout (observer.py next to this script)
    from observer import CozmoObserver
except ModuleNotFoundError:
    # Backward compatibility if this code is moved back to the old package layout
    from App.Interface.observer import CozmoObserver

def cozmo_program(robot: cozmo.robot.Robot):
    # 1. Initialize the Observer
    # We output logs slightly up from test_observer.py
    import os
    current_dir = os.path.dirname(os.path.abspath(__file__))
    logs_dir = os.path.join(current_dir, "metrics_logs")
    
    observer = CozmoObserver(script_path=__file__, output_dir=logs_dir)
    
    # 2. Start monitoring
    observer.start(robot)
    
    print("\n>>> TEST STARTED")
    print("1. Pick Cozmo up.")
    print("2. Press the backpack button.")
    print("3. Tap a cube.")
    print("4. Let Cozmo see your face (Look at him and make expressions for emotion/gaze)")
    print("5. Wait 15 seconds...\n")

    try:
        # We just let the robot sit and listen
        # The Observer handlers run in the background automatically
        time.sleep(20) 
        
    except KeyboardInterrupt:
        print("Test stopped early.")
    
    finally:
        # 3. Save and verify the file
        observer.save_session(status="completed")
        print(">>> TEST FINISHED. Check the 'metrics_logs' folder.")

# Run the program
cozmo.run_program(cozmo_program)
