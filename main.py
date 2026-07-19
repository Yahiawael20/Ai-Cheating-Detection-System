import cv2
from engine import ProctoringEngine

engine = ProctoringEngine(time_threshold=4)

cap = cv2.VideoCapture(0)

while True:
    ret, frame = cap.read()
    if not ret:
        break

    annotated = engine.process_frame(frame, flip=True)

    cv2.imshow("Cheating Detection", annotated)

    if cv2.waitKey(1) == 27:
        break

cap.release()
cv2.destroyAllWindows()
