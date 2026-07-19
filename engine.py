

import cv2
import time

from Detection.Yolo_Detection import YOLODetector
from Detection.Face_Mesh import FaceMeshDetector
from Utils.Helpers import draw_box
from tracking.tracking import Tracker
from logic.cheating_logic import CheatingDetector


class ProctoringEngine:

    def __init__(self, time_threshold=4, on_alert=None):
        self.time_threshold = time_threshold
        self.on_alert = on_alert

        self.tracker = Tracker()
        self.yolo = YOLODetector()
        self.face = FaceMeshDetector()

        self.cheating_detector = CheatingDetector(
            time_threshold=time_threshold,
            down_time_threshold=time_threshold,
            face_missing_threshold=3,
        )

        # every person_id ever seen (for the "Number of Students" stat)
        self.all_seen_ids = set()
        # person_ids currently flagged as CHEATING (score >= threshold)
        self._active_cheaters = set()

    # ------------------------------------------------------------------
    def reset(self):
        """
        Wipe all per-session state: tracker IDs, cheating scores/streaks,
        and the seen/active-cheater sets. Call this before starting a
        NEW video/camera source so a fresh session doesn't inherit IDs,
        scores, or stats left over from whatever was processed before it.
        (YOLODetector/FaceMeshDetector hold no per-person state, so they
        don't need to be rebuilt — only the tracker and cheating logic do.)
        """
        self.tracker = Tracker()
        self.cheating_detector = CheatingDetector(
            time_threshold=self.time_threshold,
            down_time_threshold=self.time_threshold,
            face_missing_threshold=3,
        )
        self.all_seen_ids = set()
        self._active_cheaters = set()

    # ------------------------------------------------------------------
    def process_frame(self, frame, flip=False, detection_width=640):
        

        if flip:
            frame = cv2.flip(frame, 1)

        orig_h, orig_w = frame.shape[:2]

        if detection_width and orig_w > detection_width:
            scale = detection_width / orig_w
            small = cv2.resize(
                frame,
                (detection_width, int(orig_h * scale)),
                interpolation=cv2.INTER_AREA,
            )
        else:
            scale = 1.0
            small = frame

        inv_scale = 1.0 / scale

        # =========================
        # YOLO (small frame — fast)
        # =========================
        detections = self.yolo.detect(small)

        phones = []
        for det in detections:
            if det["label"] == "cell phone":
                x1, y1, x2, y2 = det["box"]
                phones.append((
                    int(x1 * inv_scale), int(y1 * inv_scale),
                    int(x2 * inv_scale), int(y2 * inv_scale),
                ))

        # =========================
        # Tracking (small frame)
        # =========================
        results = self.tracker.track(small)

        for r in results:
            for box in r.boxes:

                if box.id is None:
                    continue

                person_id = int(box.id.item())

                cls = int(box.cls[0])
                label = r.names[cls]

                if label != "person":
                    continue

                self.all_seen_ids.add(person_id)

                sx1, sy1, sx2, sy2 = map(int, box.xyxy[0])

                # scale back up to original-frame coordinates so the
                # face crop keeps full resolution
                x1 = max(0, int(sx1 * inv_scale))
                y1 = max(0, int(sy1 * inv_scale))
                x2 = min(orig_w, int(sx2 * inv_scale))
                y2 = min(orig_h, int(sy2 * inv_scale))

                person_crop = frame[y1:y2, x1:x2]
                if person_crop.size == 0:
                    continue

                # =========================
                # Face direction + face count (full-res crop)
                # =========================
                direction, _, face_count = self.face.get_face_direction(person_crop)
                multiple_persons = face_count > 1

                # =========================
                # Phone Check (both boxes in original-frame space)
                # =========================
                has_phone = False
                for px1, py1, px2, py2 in phones:
                    if not (
                        x2 < px1 or
                        x1 > px2 or
                        y2 < py1 or
                        y1 > py2
                    ):
                        has_phone = True
                        break

                # =========================
                # Score-based cheating logic
                # =========================
                is_cheating, score, reason = self.cheating_detector.update(
                    person_id,
                    direction,
                    has_phone,
                    multiple_persons,
                )

                if is_cheating:
                    self._active_cheaters.add(person_id)
                else:
                    self._active_cheaters.discard(person_id)

                if reason and self.on_alert:
                    alert = {
                        "person_id": person_id,
                        "behavior": reason,
                        "score": score,
                        "is_cheating": is_cheating,
                        "timestamp": time.time(),
                        "box": (x1, y1, x2, y2),
                    }
                    self.on_alert(alert, frame.copy())

                # =========================
                # Label + Color + Draw
                # =========================
                shown_direction = direction.upper() if direction else "NO FACE"

                text = f"ID:{person_id} {shown_direction} S:{score}"

                if has_phone:
                    text += " PHONE"

                if multiple_persons:
                    text += " MULTI"

                if is_cheating:
                    text += " CHEATING"

                color = (0, 255, 0)

                if is_cheating:
                    color = (0, 0, 255)
                elif direction is None or (direction and direction.upper() in ("LEFT", "RIGHT", "DOWN")):
                    color = (0, 255, 255)

                draw_box(frame, (x1, y1, x2, y2), text, color)

        return frame

    # ------------------------------------------------------------------
    def get_stats(self):
        return {
            "total_students": len(self.all_seen_ids),
            "cheating_now": len(self._active_cheaters),
            "cheating_ids": sorted(self._active_cheaters),
        }
