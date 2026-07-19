

import os
import time
import queue
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import cv2
import customtkinter as ctk
from PIL import Image, ImageTk

from engine import ProctoringEngine
from database.firebase_db import FirebaseDB


ALERTS_DIR = "alerts"
DETECTED_VIDEOS_DIR = "detected_videos"
FIREBASE_CRED_PATH = "firebase_credentials.json"

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


class CheatingGUI(ctk.CTk):

    def __init__(self):
        super().__init__()

        self.title("Cheating Tracking and Alert System")
        self.geometry("1250x720")
        self.minsize(1000, 600)

        os.makedirs(ALERTS_DIR, exist_ok=True)
        os.makedirs(DETECTED_VIDEOS_DIR, exist_ok=True)

        self.db = self._connect_firebase()

        self.engine = ProctoringEngine(time_threshold=4, on_alert=self._on_alert)

        self.cap = None
        self.source_kind = None      # "camera" | "video" | None
        self.flip_frame = False
        self.detecting = False

        self._preview_stop = threading.Event()
        self._detection_stop = threading.Event()
        self.preview_thread = None
        self.detection_thread = None

        
        self._process_stop = threading.Event()
        self._playback_stop = threading.Event()
        self.process_thread = None
        self.playback_thread = None
        self.processing = False

        self.frame_queue = queue.Queue(maxsize=1)
        self.event_queue = queue.Queue()

        self._build_ui()
        self.after(30, self._poll_frame_queue)
        self.after(150, self._poll_event_queue)

    # ------------------------------------------------------------------
    def _connect_firebase(self):
        try:
            return FirebaseDB(cred_path=FIREBASE_CRED_PATH)
        except Exception as e:
            print(f"[Firebase] not connected: {e}")
            return None

    # ------------------------------------------------------------------
    # UI layout
    # ------------------------------------------------------------------
    def _build_ui(self):
        toolbar = ctk.CTkFrame(self, corner_radius=10)
        toolbar.pack(side="top", fill="x", padx=12, pady=12)

        ctk.CTkButton(toolbar, text="Open Camera", corner_radius=8,
                      command=self.open_camera).pack(side="left", padx=6, pady=8)
        ctk.CTkButton(toolbar, text="Add Video", corner_radius=8,
                      command=self.add_video).pack(side="left", padx=6, pady=8)

        self.remove_btn = ctk.CTkButton(
            toolbar, text="Remove Video", corner_radius=8,
            fg_color="#455a64", hover_color="#37474f",
            command=self.remove_video,
        )
        self.remove_btn.pack(side="left", padx=6, pady=8)

        self.process_btn = ctk.CTkButton(
            toolbar, text="Process Video File", corner_radius=8,
            fg_color="#6a1b9a", hover_color="#4a148c",
            command=self.process_video_file,
        )
        self.process_btn.pack(side="left", padx=6, pady=8)

        self.start_btn = ctk.CTkButton(
            toolbar, text="Start Detection", corner_radius=8,
            fg_color="#2e7d32", hover_color="#1b5e20",
            command=self._start_detection,
        )
        self.start_btn.pack(side="left", padx=6, pady=8)

        self.stop_btn = ctk.CTkButton(
            toolbar, text="Stop Detection", corner_radius=8,
            fg_color="#c62828", hover_color="#8e0000",
            command=self._stop_detection,
            state="disabled",
        )
        self.stop_btn.pack(side="left", padx=6, pady=8)

        ctk.CTkButton(toolbar, text="Show Logs", corner_radius=8,
                      fg_color="#455a64", hover_color="#37474f",
                      command=self.show_logs).pack(side="left", padx=6, pady=8)

        self.status_label = ctk.CTkLabel(toolbar, text="No video or camera selected",
                                          text_color="gray")
        self.status_label.pack(side="left", padx=16)

        self.db_status_label = ctk.CTkLabel(
            toolbar,
            text=("Firebase: connected" if self.db else "Firebase: not connected"),
            text_color=("#66bb6a" if self.db else "#ef5350"),
        )
        self.db_status_label.pack(side="right", padx=10)

        main = ctk.CTkFrame(self, fg_color="transparent")
        main.pack(fill="both", expand=True, padx=12, pady=(0, 12))

        # ---- video area (kept modest — not a giant black box) ----
        video_card = ctk.CTkFrame(main, corner_radius=10)
        video_card.pack(side="left", fill="both", expand=True, padx=(0, 12))

        self.video_label = ctk.CTkLabel(
            video_card,
            text="No video or camera selected",
            fg_color="#1a1a1a", text_color="gray", corner_radius=10,
            font=("Segoe UI", 15),
        )
        self.video_label.pack(fill="both", expand=True, padx=14, pady=14)

        # ---- right column: stats + logs button ----
        side = ctk.CTkFrame(main, width=320, corner_radius=10)
        side.pack(side="right", fill="y")
        side.pack_propagate(False)

        ctk.CTkLabel(side, text="Statistics", font=("Segoe UI", 15, "bold")).pack(
            anchor="w", padx=16, pady=(16, 8))

        self.stat_students = ctk.CTkLabel(side, text="Number of Students: 0",
                                           font=("Segoe UI", 13))
        self.stat_students.pack(anchor="w", padx=16, pady=4)

        self.stat_cheating = ctk.CTkLabel(side, text="Number of Cheating Cases: 0",
                                           font=("Segoe UI", 13))
        self.stat_cheating.pack(anchor="w", padx=16, pady=4)

        self.stat_status = ctk.CTkLabel(side, text="Current Status: Stopped",
                                         font=("Segoe UI", 13), text_color="gray")
        self.stat_status.pack(anchor="w", padx=16, pady=4)

        self.stat_ids = ctk.CTkLabel(side, text="Cheating IDs: -",
                                      font=("Segoe UI", 12), text_color="gray",
                                      wraplength=280, justify="left")
        self.stat_ids.pack(anchor="w", padx=16, pady=(4, 16))

        ctk.CTkFrame(side, height=2, fg_color="#333333").pack(fill="x", padx=16, pady=8)

        ctk.CTkLabel(side, text="Recent Events", font=("Segoe UI", 15, "bold")).pack(
            anchor="w", padx=16, pady=(8, 8))

        self.log_box = ctk.CTkTextbox(side, state="disabled", font=("Consolas", 11))
        self.log_box.pack(fill="both", expand=True, padx=16, pady=(0, 16))

    # ------------------------------------------------------------------
    # Source selection (raw preview — no AI yet)
    # ------------------------------------------------------------------
    def open_camera(self):
        self._release_source()
        cap = cv2.VideoCapture(0)
        if not cap.isOpened():
            messagebox.showerror("Camera", "Couldn't open the webcam.")
            return
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        self.cap = cap
        self.source_kind = "camera"
        self.flip_frame = True
        self.status_label.configure(text="Camera ready — press Start Detection", text_color="#4fc3f7")
        self._start_preview()

    def add_video(self):
        path = filedialog.askopenfilename(
            title="Select exam video",
            filetypes=[("Video files", "*.mp4 *.avi *.mov *.mkv"), ("All files", "*.*")],
        )
        if not path:
            return
        self._release_source()
        cap = cv2.VideoCapture(path)
        if not cap.isOpened():
            messagebox.showerror("Video", "Couldn't open that video file.")
            return
        self.cap = cap
        self.source_kind = "video"
        self.flip_frame = False
        self.status_label.configure(text=f"Loaded {os.path.basename(path)} — press Start Detection",
                                     text_color="#4fc3f7")
        self._start_preview()

    def remove_video(self):
        """Clear whatever's currently loaded (camera or video) so the
        user can pick a different one next — also wipes the engine's
        session state (IDs, scores, stats) so the next source starts
        clean instead of inheriting anything from this one."""
        self._release_source()
        self.status_label.configure(text="Video removed — add a camera or video to continue",
                                     text_color="gray")

    def _release_source(self):
        self._stop_detection()
        self._stop_preview()
        self._stop_processing_and_playback()
        if self.cap is not None:
            self.cap.release()
            self.cap = None
        self.source_kind = None
        self.engine.reset()
        self._update_dashboard(self.engine.get_stats())
        self.video_label.configure(image="", text="No video or camera selected")
        self.start_btn.configure(state="normal")
        self.stop_btn.configure(state="disabled")
        self.process_btn.configure(state="normal")

    # ------------------------------------------------------------------
    # Process a video file end-to-end: run detection over every frame as
    # fast as the machine can go (no live preview needed), save the fully
    # annotated result to DETECTED_VIDEOS_DIR, and — once done — play that
    # saved file back at its normal/original speed. Cheating screenshots
    # + Firebase logging fire exactly like they do for camera/live video,
    # since it's the same engine.on_alert callback either way.
    # ------------------------------------------------------------------
    def process_video_file(self):
        path = filedialog.askopenfilename(
            title="Select video to process",
            filetypes=[("Video files", "*.mp4 *.avi *.mov *.mkv"), ("All files", "*.*")],
        )
        if not path:
            return

        self._release_source()
        self.source_kind = "processed_video"
        self.cap = None  # this pipeline owns its own VideoCapture, not self.cap

        self.processing = True
        self.start_btn.configure(state="disabled")
        self.stop_btn.configure(state="disabled")
        self.process_btn.configure(state="disabled")
        self.status_label.configure(text="Detecting... 0%", text_color="#ba68c8")
        self.video_label.configure(
            image="",
            text="🔄 Detecting Cheating in Video...\n\n0%\n\nPlease wait, the result will appear automatically",
        )

        self._process_stop.clear()
        self.process_thread = threading.Thread(
            target=self._process_video_loop, args=(path,), daemon=True
        )
        self.process_thread.start()

    def _process_video_loop(self, path):
        cap = cv2.VideoCapture(path)
        if not cap.isOpened():
            self.event_queue.put(("__processing_error__", "Couldn't open that video file."))
            return

        fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 0

        base = os.path.splitext(os.path.basename(path))[0]
        ts = time.strftime("%Y%m%d_%H%M%S")
        out_path = os.path.join(DETECTED_VIDEOS_DIR, f"{base}_detected_{ts}.mp4")

        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        writer = cv2.VideoWriter(out_path, fourcc, fps, (width, height))

        frame_idx = 0
        try:
            while not self._process_stop.is_set():
                ret, frame = cap.read()
                if not ret:
                    break

                annotated = self.engine.process_frame(frame, flip=False)
                writer.write(annotated)

                frame_idx += 1
                # no live frame preview here on purpose — the big screen
                # just shows the "Detecting..." message + % while this
                # runs, then the finished, saved video plays automatically
                if total_frames and frame_idx % 5 == 0:
                    pct = min(100, int(frame_idx * 100 / total_frames))
                    self.event_queue.put(("__processing_progress__", pct))
                self.event_queue.put(("__stats__", self.engine.get_stats()))
        finally:
            cap.release()
            writer.release()

        if self._process_stop.is_set():
            return

        self.event_queue.put(("__processing_progress__", 100))
        self.event_queue.put(("__processing_done__", (out_path, fps)))

    def _stop_processing_and_playback(self):
        self._process_stop.set()
        if self.process_thread and self.process_thread.is_alive():
            self.process_thread.join(timeout=1)
        self.process_thread = None

        self._playback_stop.set()
        if self.playback_thread and self.playback_thread.is_alive():
            self.playback_thread.join(timeout=1)
        self.playback_thread = None

        self.processing = False

    def _start_playback(self, path, fps):
        self._playback_stop.clear()
        self.playback_thread = threading.Thread(
            target=self._playback_loop, args=(path, fps), daemon=True
        )
        self.playback_thread.start()

    def _playback_loop(self, path, fps):
        cap = cv2.VideoCapture(path)
        delay = 1.0 / fps if fps > 0 else 1.0 / 25
        while not self._playback_stop.is_set():
            ret, frame = cap.read()
            if not ret:
                break
            self._push_frame(frame)
            time.sleep(delay)
        cap.release()
        if not self._playback_stop.is_set():
            self.event_queue.put(("__playback_finished__", None))

    # ------------------------------------------------------------------
    # Raw preview thread (no AI)
    # ------------------------------------------------------------------
    def _start_preview(self):
        self._preview_stop.clear()
        self.preview_thread = threading.Thread(target=self._preview_loop, daemon=True)
        self.preview_thread.start()

    def _stop_preview(self):
        self._preview_stop.set()
        if self.preview_thread and self.preview_thread.is_alive():
            self.preview_thread.join(timeout=1)
        self.preview_thread = None

    def _preview_loop(self):
        cap = self.cap
        while not self._preview_stop.is_set() and cap is not None:
            ret, frame = cap.read()
            if not ret:
                if self.source_kind == "video":
                    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    continue
                break
            if self.flip_frame:
                frame = cv2.flip(frame, 1)
            self._push_frame(frame)
            time.sleep(0.03)

    # ------------------------------------------------------------------
    # Detection (AI) thread — toggled by the Start/Stop Detection button
    # ------------------------------------------------------------------
    def _start_detection(self):
        if self.cap is None:
            messagebox.showwarning("No source", "Open Camera or Add Video first.")
            return
        if self.detecting:
            return

        self._stop_preview()
        self._detection_stop.clear()
        self.detecting = True
        self.start_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self.status_label.configure(text="Detection running...", text_color="#66bb6a")
        self.stat_status.configure(text="Current Status: Running", text_color="#66bb6a")

        self.detection_thread = threading.Thread(target=self._detection_loop, daemon=True)
        self.detection_thread.start()

    def _stop_detection(self):
        self._detection_stop.set()
        if self.detection_thread and self.detection_thread.is_alive():
            self.detection_thread.join(timeout=1)
        self.detection_thread = None
        self.detecting = False
        self.start_btn.configure(state="normal")
        self.stop_btn.configure(state="disabled")
        self.stat_status.configure(text="Current Status: Stopped", text_color="gray")

    def _detection_loop(self):
        cap = self.cap
        while not self._detection_stop.is_set() and cap is not None:
            ret, frame = cap.read()
            if not ret:
                break
            annotated = self.engine.process_frame(frame, flip=self.flip_frame)
            self._push_frame(annotated)
            self.event_queue.put(("__stats__", self.engine.get_stats()))

        if self.source_kind == "video":
            self.event_queue.put(("__video_finished__", None))

    def _push_frame(self, frame):
        try:
            self.frame_queue.get_nowait()
        except queue.Empty:
            pass
        try:
            self.frame_queue.put_nowait(frame)
        except queue.Full:
            pass

    # ------------------------------------------------------------------
    # Alerts: fired from engine.on_alert on the detection thread —
    # save screenshot locally, log to Firebase, push to GUI via queue.
    # ------------------------------------------------------------------
    def _on_alert(self, alert, frame_bgr):
        ts = time.strftime("%Y%m%d_%H%M%S")
        reason_tag = "".join(c for c in alert["behavior"] if c.isalnum())[:20]
        filename = f"ID_{alert['person_id']}_{reason_tag}_{ts}.jpg"
        image_path = os.path.join(ALERTS_DIR, filename)
        cv2.imwrite(image_path, frame_bgr)

        alert["image_path"] = image_path
        alert["datetime"] = time.strftime("%Y-%m-%d %H:%M:%S")

        if self.db:
            try:
                self.db.save_alert(
                    person_id=alert["person_id"],
                    behavior=alert["behavior"],
                    confidence=alert["score"],
                    screenshot_local_path=image_path,
                )
            except Exception as e:
                print(f"[Firebase] failed to save alert: {e}")

        self.event_queue.put(("event", alert))

    # ------------------------------------------------------------------
    # Main-thread polling (safe to touch widgets here)
    # ------------------------------------------------------------------
    def _poll_frame_queue(self):
        try:
            frame = self.frame_queue.get_nowait()
            self._display_frame(frame)
        except queue.Empty:
            pass
        self.after(30, self._poll_frame_queue)

    def _display_frame(self, frame):
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        img = Image.fromarray(rgb)
        w = self.video_label.winfo_width() or 700
        h = self.video_label.winfo_height() or 500
        img.thumbnail((max(w, 200), max(h, 200)))
        imgtk = ImageTk.PhotoImage(image=img)
        self.video_label.imgtk = imgtk
        self.video_label.configure(image=imgtk, text="")

    def _poll_event_queue(self):
        while not self.event_queue.empty():
            kind, payload = self.event_queue.get()
            if kind == "event":
                self._add_log_entry(payload)
            elif kind == "__stats__":
                self._update_dashboard(payload)
            elif kind == "__video_finished__":
                self.status_label.configure(text="Video finished", text_color="gray")
                self._stop_detection()
            elif kind == "__processing_progress__":
                self.status_label.configure(text=f"Detecting... {payload}%", text_color="#ba68c8")
                self.video_label.configure(
                    text=f"🔄 Detecting Cheating in Video...\n\n{payload}%\n\n"
                         "Please wait, the result will appear automatically"
                )
            elif kind == "__processing_error__":
                self.processing = False
                self.start_btn.configure(state="normal")
                self.process_btn.configure(state="normal")
                self.status_label.configure(text=payload, text_color="#ef5350")
                messagebox.showerror("Process Video", payload)
            elif kind == "__processing_done__":
                out_path, fps = payload
                self.processing = False
                self.process_btn.configure(state="normal")
                self.status_label.configure(
                    text=f"Saved to {out_path} — playing back", text_color="#66bb6a")
                self._start_playback(out_path, fps)
            elif kind == "__playback_finished__":
                self.status_label.configure(text="Playback finished", text_color="gray")
        self.after(150, self._poll_event_queue)

    def _add_log_entry(self, alert):
        line = (
            f"ID:{alert['person_id']} | {alert['behavior']} | "
            f"score:{alert['score']} | {time.strftime('%H:%M:%S')}\n"
        )
        self.log_box.configure(state="normal")
        self.log_box.insert("end", line)
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    def _update_dashboard(self, stats):
        self.stat_students.configure(text=f"Number of Students: {stats['total_students']}")
        self.stat_cheating.configure(text=f"Number of Cheating Cases: {stats['cheating_now']}")
        ids_text = ", ".join(str(i) for i in stats["cheating_ids"]) or "-"
        self.stat_ids.configure(text=f"Cheating IDs: {ids_text}")

    # ------------------------------------------------------------------
    # Show Logs — pulls the alert history straight from Firestore
    # ------------------------------------------------------------------
    def show_logs(self):
        if not self.db:
            messagebox.showinfo("Logs", "Firebase isn't connected, so there's no log history to show.")
            return

        try:
            records = self.db.get_alerts(limit=300)
        except Exception as e:
            messagebox.showerror("Logs", f"Couldn't load logs from Firebase:\n{e}")
            return

        win = ctk.CTkToplevel(self)
        win.title("Cheating Logs")
        win.geometry("800x480")

        style = ttk.Style(win)
        style.theme_use("default")
        style.configure("Treeview", background="#2b2b2b", fieldbackground="#2b2b2b",
                         foreground="white", rowheight=24)
        style.configure("Treeview.Heading", background="#1f1f1f", foreground="white")

        columns = ("id", "time", "reason", "score", "image")
        tree = ttk.Treeview(win, columns=columns, show="headings")
        tree.heading("id", text="ID")
        tree.heading("time", text="Time")
        tree.heading("reason", text="Reason")
        tree.heading("score", text="Score")
        tree.heading("image", text="Image")
        tree.column("id", width=50, anchor="center")
        tree.column("time", width=150)
        tree.column("reason", width=200)
        tree.column("score", width=60, anchor="center")
        tree.column("image", width=260)
        tree.pack(fill="both", expand=True, padx=10, pady=10)

        for rec in records:
            image_path = rec.get("screenshot_local_path", "")
            tree.insert("", "end", values=(
                rec.get("person_id", ""),
                rec.get("datetime", ""),
                rec.get("behavior", ""),
                rec.get("confidence", ""),
                os.path.basename(image_path) if image_path else "",
            ), tags=(image_path,))

        def open_image(event):
            selection = tree.selection()
            if not selection:
                return
            tags = tree.item(selection[0], "tags")
            if not tags or not tags[0] or not os.path.exists(tags[0]):
                messagebox.showinfo("Screenshot", "Image file not found locally.")
                return
            top = ctk.CTkToplevel(win)
            top.title("Screenshot")
            img = Image.open(tags[0])
            img.thumbnail((800, 600))
            imgtk = ImageTk.PhotoImage(img)
            label = tk.Label(top, image=imgtk)
            label.image = imgtk
            label.pack()

        tree.bind("<Double-1>", open_image)

    # ------------------------------------------------------------------
    def run(self):
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.mainloop()

    def _on_close(self):
        self._detection_stop.set()
        self._preview_stop.set()
        self._process_stop.set()
        self._playback_stop.set()
        if self.detection_thread:
            self.detection_thread.join(timeout=1)
        if self.preview_thread:
            self.preview_thread.join(timeout=1)
        if self.process_thread:
            self.process_thread.join(timeout=1)
        if self.playback_thread:
            self.playback_thread.join(timeout=1)
        if self.cap is not None:
            self.cap.release()
        self.destroy()
