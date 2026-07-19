

import time


class CheatingDetector:

    SCORE_THRESHOLD = 80

    def __init__(
        self,
        time_threshold=4,
        down_time_threshold=4,
        face_missing_threshold=3,
        down_repeat_window=60,
        down_repeat_count=5,
    ):
        self.time_threshold = time_threshold              # LEFT / RIGHT
        self.down_time_threshold = down_time_threshold     # DOWN
        self.face_missing_threshold = face_missing_threshold
        self.down_repeat_window = down_repeat_window
        self.down_repeat_count = down_repeat_count

        # per-person running score
        self._scores = {}

        # current direction streak: person_id -> {"direction", "start_time"}
        self._direction_state = {}
        # whether THIS streak already awarded its points (avoid re-adding
        # every frame while still looking the same way)
        self._direction_awarded = {}

        # face-missing streak: person_id -> start_time
        self._missing_state = {}
        self._missing_awarded = {}

        # timestamps of recent "Looking Down" triggers, for the
        # repeated-down bonus
        self._down_events = {}
        self._down_bonus_given = {}

        # edge-trigger flags for the two "immediate cheating" signals —
        # without these, has_phone/multiple_persons being True on every
        # frame would re-fire the alert every single frame too
        self._phone_awarded = {}
        self._multi_awarded = {}

    # ------------------------------------------------------------------
    def update(self, person_id, direction, has_phone=False, multiple_persons=False):
        now = time.time()
        self._scores.setdefault(person_id, 0)

        # ---- immediate triggers: bypass the score, straight to cheating,
        # but only fire ONCE per continuous occurrence (edge triggered) —
        # same idea as the direction streaks below.
        if has_phone:
            if not self._phone_awarded.get(person_id):
                self._phone_awarded[person_id] = True
                self._scores[person_id] = max(self._scores[person_id], self.SCORE_THRESHOLD)
                return True, self._scores[person_id], "Phone Detected"
            return True, self._scores[person_id], None
        else:
            self._phone_awarded[person_id] = False

        if multiple_persons:
            if not self._multi_awarded.get(person_id):
                self._multi_awarded[person_id] = True
                self._scores[person_id] = max(self._scores[person_id], self.SCORE_THRESHOLD)
                return True, self._scores[person_id], "Multiple Persons"
            return True, self._scores[person_id], None
        else:
            self._multi_awarded[person_id] = False

        direction = direction.upper() if direction else "MISSING"
        reason = None

        # ---- no face visible at all: Face Missing / Backward
        if direction == "MISSING":
            start = self._missing_state.get(person_id)
            if start is None:
                self._missing_state[person_id] = now
                elapsed = 0.0
            else:
                elapsed = now - start

            if elapsed >= self.face_missing_threshold and not self._missing_awarded.get(person_id):
                self._scores[person_id] += 50
                self._missing_awarded[person_id] = True
                reason = "Face Missing / Backward"

            # no face -> any left/right/down streak is meaningless now
            self._direction_state.pop(person_id, None)
            self._direction_awarded.pop(person_id, None)

        else:
            # face is visible again -> clear the missing streak
            self._missing_state.pop(person_id, None)
            self._missing_awarded.pop(person_id, None)

            if direction in ("LEFT", "RIGHT", "DOWN"):
                state = self._direction_state.get(person_id)

                if state and state["direction"] == direction:
                    elapsed = now - state["start_time"]
                else:
                    self._direction_state[person_id] = {"direction": direction, "start_time": now}
                    self._direction_awarded[person_id] = False
                    elapsed = 0.0

                threshold = self.down_time_threshold if direction == "DOWN" else self.time_threshold

                if elapsed >= threshold and not self._direction_awarded.get(person_id, False):
                    points = 20 if direction == "DOWN" else 40
                    self._scores[person_id] += points
                    self._direction_awarded[person_id] = True
                    reason = f"Looking {direction.title()}"

                    if direction == "DOWN":
                        events = self._down_events.setdefault(person_id, [])
                        events.append(now)
                        events[:] = [t for t in events if now - t <= self.down_repeat_window]

                        if len(events) >= self.down_repeat_count and not self._down_bonus_given.get(person_id):
                            self._scores[person_id] += 20
                            self._down_bonus_given[person_id] = True
                            reason = "Repeated Looking Down"

            else:
                # CENTER / FORWARD -> reset the direction streak
                self._direction_state.pop(person_id, None)
                self._direction_awarded.pop(person_id, None)

        score = self._scores[person_id]
        is_cheating = score >= self.SCORE_THRESHOLD
        return is_cheating, score, reason

    # ------------------------------------------------------------------
    def get_score(self, person_id):
        return self._scores.get(person_id, 0)

    def reset(self, person_id):
        """Optional: clear a person's score/state (e.g. if you want to
        forgive and restart tracking someone mid-session)."""
        self._scores.pop(person_id, None)
        self._direction_state.pop(person_id, None)
        self._direction_awarded.pop(person_id, None)
        self._missing_state.pop(person_id, None)
        self._missing_awarded.pop(person_id, None)
        self._down_events.pop(person_id, None)
        self._down_bonus_given.pop(person_id, None)
        self._phone_awarded.pop(person_id, None)
        self._multi_awarded.pop(person_id, None)
