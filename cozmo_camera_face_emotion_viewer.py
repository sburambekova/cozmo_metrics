import cozmo
import time


EXPRESSION_LABELS = {
    getattr(cozmo.faces, "FACIAL_EXPRESSION_UNKNOWN", "unknown"): "Unknown",
    getattr(cozmo.faces, "FACIAL_EXPRESSION_NEUTRAL", "neutral"): "Neutral",
    getattr(cozmo.faces, "FACIAL_EXPRESSION_HAPPY", "happy"): "Happy",
    getattr(cozmo.faces, "FACIAL_EXPRESSION_SURPRISED", "surprised"): "Surprised",
    getattr(cozmo.faces, "FACIAL_EXPRESSION_ANGRY", "angry"): "Angry",
    getattr(cozmo.faces, "FACIAL_EXPRESSION_SAD", "sad"): "Sad",
}


def cozmo_program(robot: cozmo.robot.Robot):
    robot.camera.image_stream_enabled = True
    if hasattr(robot, "enable_facial_expression_estimation"):
        robot.enable_facial_expression_estimation(True)

    print("Camera stream active in Cozmo viewer window.")
    print("Supported expressions: unknown, neutral, happy, surprised, angry, sad")
    print("Press Ctrl+C in terminal to stop.\n")

    def upsert_face(face):
        face_id = getattr(face, "face_id", "unknown")
        name = getattr(face, "name", "") or "Unknown"
        expression_key = (getattr(face, "expression", "") or "unknown").lower()
        expression = EXPRESSION_LABELS.get(expression_key, "Unknown")
        expression_score = getattr(face, "expression_score", 0)
        print(f"[Face {face_id}] Name={name} Emotion={expression} Score={expression_score}")

    def on_face_appeared(evt, face, **kwargs):
        print(f"[Face {getattr(face, 'face_id', 'unknown')}] Appeared")
        upsert_face(face)

    def on_face_observed(evt, face, **kwargs):
        upsert_face(face)

    def on_face_disappeared(evt, face, **kwargs):
        print(f"[Face {getattr(face, 'face_id', 'unknown')}] Disappeared")

    robot.world.add_event_handler(cozmo.faces.EvtFaceAppeared, on_face_appeared)
    robot.world.add_event_handler(cozmo.faces.EvtFaceObserved, on_face_observed)
    robot.world.add_event_handler(cozmo.faces.EvtFaceDisappeared, on_face_disappeared)

    try:
        while True:
            time.sleep(0.1)
    except KeyboardInterrupt:
        pass

    robot.world.remove_event_handler(cozmo.faces.EvtFaceAppeared, on_face_appeared)
    robot.world.remove_event_handler(cozmo.faces.EvtFaceObserved, on_face_observed)
    robot.world.remove_event_handler(cozmo.faces.EvtFaceDisappeared, on_face_disappeared)


if __name__ == "__main__":
    try:
        import tkinter  # noqa: F401
        viewer_available = True
    except Exception:
        viewer_available = False
        print(
            "Tk viewer is not available in this environment "
            "(missing _tkinter). Running without on-screen camera window."
        )
        print(
            "To enable on-screen camera display, install Tk support in this Python environment."
        )

    cozmo.run_program(cozmo_program, use_viewer=viewer_available, use_3d_viewer=False)
