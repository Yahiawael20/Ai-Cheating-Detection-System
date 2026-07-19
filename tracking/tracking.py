from ultralytics import YOLO

class Tracker:
    def __init__(self, model_path="yolov8s.pt"):
        self.model = YOLO(model_path)

    def track(self, frame):
        results = self.model.track(
            frame,
            persist=True,
            tracker="botsort.yaml"
        )
        return results
