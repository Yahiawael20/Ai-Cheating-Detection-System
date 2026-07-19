from ultralytics import YOLO
import cv2

class YOLODetector:
    def __init__(self):
        self.model = YOLO("yolov8s.pt")

    def detect(self, frame):
        results = self.model(frame)
        detections = []

        for r in results:
            for box in r.boxes:
                cls = int(box.cls[0])
                label = self.model.names[cls]

                if label in ["person", "cell phone"]:
                    x1, y1, x2, y2 = map(int, box.xyxy[0])
                    
                    detections.append({
                        "label": label,
                        "box": (x1, y1, x2, y2)
                    })

        return detections
