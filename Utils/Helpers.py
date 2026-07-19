import cv2

def draw_box(frame, box, label, color=(0,255,0)):
    x1, y1, x2, y2 = box

    # Rectangle
    cv2.rectangle(frame, (x1,y1),(x2,y2), color, 2)

    # Background للـ text
    (w, h), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 2)
    cv2.rectangle(frame, (x1, y1 - 25), (x1 + w, y1), color, -1)

    # Text
    cv2.putText(frame, label, (x1, y1 - 5),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0,0,0), 2)
