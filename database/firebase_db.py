

import os
import datetime

import firebase_admin
from firebase_admin import credentials, firestore


class FirebaseDB:

    COLLECTION = "cheating_alerts"

    def __init__(self, cred_path="firebase_credentials.json"):  # cred_path is your Firebase service account JSON file path 

        if not os.path.exists(cred_path):
            raise FileNotFoundError(
                f"Firebase credentials file not found at '{cred_path}'.\n"
                "Download it from Firebase Console -> Project Settings -> "
                "Service Accounts -> Generate new private key, then place "
                "it next to main_gui.py."
            )

        if not firebase_admin._apps:
            cred = credentials.Certificate(cred_path)
            firebase_admin.initialize_app(cred)

        self.db = firestore.client()

    # ------------------------------------------------------------------
    def save_alert(self, person_id, behavior, confidence, screenshot_local_path):
        alert_data = {
            "person_id": person_id,
            "behavior": behavior,
            "confidence": confidence,
            "datetime": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "timestamp": firestore.SERVER_TIMESTAMP,
            "screenshot_local_path": screenshot_local_path,
        }

        doc_ref = self.db.collection(self.COLLECTION).add(alert_data)[1]
        alert_data["id"] = doc_ref.id
        return alert_data

    # ------------------------------------------------------------------
    def get_alerts(self, limit=200):
        docs = (
            self.db.collection(self.COLLECTION)
            .order_by("timestamp", direction=firestore.Query.DESCENDING)
            .limit(limit)
            .stream()
        )

        alerts = []
        for doc in docs:
            data = doc.to_dict()
            data["id"] = doc.id
            alerts.append(data)

        return alerts
