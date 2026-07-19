# 🎓 AI Cheating Detection System

> Intelligent Real-Time Exam Monitoring using Computer Vision & AI

---

##  Overview

This project is an **AI-powered cheating detection system** that monitors students during exams using a camera or uploaded video.

It detects suspicious behaviors such as:
-  Looking left / right / down / backward
-  Phone usage
-  Multiple persons
-  Face absence

Then evaluates them using a **Scoring System** instead of direct detection.

---

##  Features

-  Live Camera Support  
-  Upload Video  
-  Multi-person Tracking (ID لكل طالب)  
-  Head Pose Detection  
-  Phone Detection (YOLO)  
-  Real-time Cheating Alerts  
-  Smart Scoring System  
-  GUI Interface  
-  Firebase Integration  
-  Auto Screenshot for Cheating Cases  

---

##  How It Works

1. Choose input:
   - Open Camera  
   - Upload Video  

2. Click **Start Detection**

3. System will:
   - Detect persons using YOLO  
   - Track each student  
   - Detect face direction  
   - Check phone usage  

4. Apply scoring system

5. If score ≥ 80 → 🚨 Cheating

---

##  Scoring System

| Behavior | Score |
|--------|------|
| Looking Right > 4 sec | +40 |
| Looking Left > 4 sec | +40 |
| Looking Backward > 4 sec | +40 |
| Looking Down > 4 sec | +20 |
| Looking Down 5 times / minute | +20 |
| Face Missing > 3 sec | +50 |

---

##  Instant Cheating Cases

-  Phone detected  
-  Multiple persons  

---

##  Final Decision

- Score < 80 → ✅ Normal  
- Score ≥ 80 → 🚨 Cheating  

---

##  GUI Features

-  Open Camera  
-  Upload Video  
-  Start Detection  
-  Live Statistics:
  - Number of Students  
  - Cheating Cases  
-  Logs Panel (Button)  
-  "No Video Attached" placeholder  




##  Technologies Used

- Python 
- OpenCV  
- YOLO  
- MediaPipe  
- Tracking Algorithm  
- Firebase  
- Tkinter / PyQt  

---

# 🛠️ Installation & Setup

```bash
 1️⃣ Clone the repo
git clone https://github.com/Yahiawael20/cheating-detection.git

 2️⃣ Enter project folder
cd cheating-detection

 3️⃣ Install requirements
pip install -r requirements.txt

 4️⃣  Firebase Setup (manual step)
 - Go to Firebase Console.
 - Create a new project.
 - Open Project Settings > Service Accounts.
 - Click "Generate New Private Key"
 - A file will be downloaded named: firebase_credentials.json

 5️⃣ Put File In This Location
 cheating-detection/
 ├── firebase_credentials.json
 ├── main_gui.py

 6️⃣ use path in database code

 7️⃣ python main_gui.py
