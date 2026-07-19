import mediapipe as mp
import cv2


class FaceMeshDetector:
    def __init__(self, left_ratio=0.45, right_ratio=0.55, down_ratio=0.62):

        self.mp_face = mp.solutions.face_mesh
        self.face_mesh = self.mp_face.FaceMesh(
            static_image_mode=False,
            max_num_faces=2,
            refine_landmarks=False,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        self.left_ratio = left_ratio
        self.right_ratio = right_ratio
        self.down_ratio = down_ratio

        # Standard MediaPipe FaceMesh (468-point model) landmark indices
        self.NOSE_TIP = 1
        self.FACE_LEFT_EDGE = 234
        self.FACE_RIGHT_EDGE = 454
        self.FACE_TOP = 10        # forehead
        self.FACE_BOTTOM = 152    # chin

    def get_face_direction(self, frame):
        """
        Returns (direction, point, face_count):
          direction: "Left" / "Right" / "Down" / "Forward" / None
                     (None = no face visible at all in this crop)
          point: (x, y) pixel position of the nose tip, or None
          face_count: how many separate faces MediaPipe found in this
                      crop (0, 1, or 2+) — more than 1 means someone
                      else is visible in this student's box.
        """
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = self.face_mesh.process(rgb)

        if not results.multi_face_landmarks:
            return None, None, 0

        face_count = len(results.multi_face_landmarks)

        # direction is computed from the first/primary face only
        landmarks = results.multi_face_landmarks[0].landmark

        nose = landmarks[self.NOSE_TIP]
        left_edge = landmarks[self.FACE_LEFT_EDGE]
        right_edge = landmarks[self.FACE_RIGHT_EDGE]
        top = landmarks[self.FACE_TOP]
        bottom = landmarks[self.FACE_BOTTOM]

        h, w, _ = frame.shape
        x, y = int(nose.x * w), int(nose.y * h)

        face_width = right_edge.x - left_edge.x
        face_height = bottom.y - top.y

        if abs(face_width) < 1e-4 or abs(face_height) < 1e-4:
            return None, None, face_count

        h_ratio = (nose.x - left_edge.x) / face_width
        v_ratio = (nose.y - top.y) / face_height

        if h_ratio < self.left_ratio:
            direction = "Left"
        elif h_ratio > self.right_ratio:
            direction = "Right"
        elif v_ratio > self.down_ratio:
            direction = "Down"
        else:
            direction = "Forward"

        return direction, (x, y), face_count
