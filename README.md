# IoT-Based Face Recognition and Threat Detection System

## 📖 Project Description

This project was developed as a **college IoT project** to create a smart surveillance and threat detection system using computer vision and embedded systems.

The system is capable of detecting illegal or dangerous objects such as **guns, knives, and other suspicious items**, as well as identifying **wanted or unauthorized persons** through face recognition.

Whenever a threat is detected, the system:

* Activates an alarm using a buzzer
* Captures the detected image
* Records GPS location, date, and time
* Stores the detection data in Firebase
* Displays the detection details on a web dashboard
* Notifies the administrator about the threat

---

## 🚀 Features

* Real-time object detection using YOLOv8
* Face recognition for known/wanted individuals
* Automatic threat detection and alert generation
* GPS-based location tracking
* Date and time logging
* Firebase integration for cloud data storage
* Web dashboard for monitoring detections
* Pan-Tilt camera movement using servo motors
* ESP32-CAM based wireless surveillance

---

## 🛠️ Technologies Used

### Software

* Python
* Flask
* OpenCV
* YOLOv8 (Ultralytics)
* Face Recognition
* Firebase Admin SDK
* HTML
* CSS

### Hardware

* ESP32-CAM
* Neo-8M GPS Module
* Pan-Tilt Servo Mechanism
* Buzzer
* External Power Supply
* FTDI Programmer (for ESP32-CAM programming)

---

## ⚙️ System Architecture

```text
ESP32-CAM
     │
     ▼
 Flask Server
     │
     ├── YOLOv8 Object Detection
     │
     ├── Face Recognition
     │
     ▼
 Threat Detection
     │
     ├── Activate Buzzer
     ├── Capture Image
     ├── Get GPS Location
     ├── Get Date & Time
     │
     ▼
 Firebase Database
     │
     ▼
 Web Dashboard
```

---

## 🔍 Workflow

1. ESP32-CAM captures live video frames.
2. Frames are streamed to the Flask server.
3. YOLOv8 analyzes the frames and detects dangerous objects.
4. Face recognition identifies known or wanted persons.
5. If a threat is detected:

   * Alarm buzzer is activated
   * Detection image is captured
   * GPS coordinates are recorded
   * Date and time are logged
6. Detection data is uploaded to Firebase.
7. The dashboard displays:

   * Detection image
   * Detected object/person
   * GPS location
   * Date and time
   * Threat details

---

## 📂 Project Structure

```text
.
├── CameraWebServer/
├── known_faces/
├── esp32_ai_server.py
├── index.html
├── yolov8n.pt
├── alerts/
└── README.md
```

---

## 📋 Prerequisites

### Hardware Requirements

* ESP32-CAM Module
* FTDI Programmer
* Neo-8M GPS Module
* Buzzer
* Servo Motors (Pan-Tilt Setup)
* External Power Supply (5V recommended)
* USB Cable
* Computer (Windows/Linux/macOS)

### Software Requirements

* Python 3.10+
* Arduino IDE
* Git

### Python Libraries

Install required packages:

```bash
pip install flask opencv-python ultralytics face_recognition firebase-admin numpy
```

---

## 🔧 Setup Instructions

### 1. Clone the Repository

```bash
git clone https://github.com/your-username/your-repository.git
cd your-repository
```

### 2. Install Dependencies

```bash
pip install flask opencv-python ultralytics face_recognition firebase-admin numpy
```

### 3. Configure Firebase

Create your own Firebase project and download the Firebase Service Account Key.

> Note: Firebase credentials are not included in this repository for security reasons.

### 4. Upload ESP32-CAM Code

Open the Arduino project in the `CameraWebServer` folder and upload it to the ESP32-CAM.

### 5. Connect Hardware

* ESP32-CAM
* GPS Module
* Servo Motors
* Buzzer
* External Power Supply

### 6. Start the Flask Server

```bash
python esp32_ai_server.py
```

### 7. Open the Dashboard

Open the generated local server URL in your browser.

---

## 🗄️ Firebase Data Stored

Each detection record contains:

* Detection Image
* Object/Person Name
* Confidence Score
* GPS Coordinates
* Date
* Time
* Threat Type

---

## 🔐 Security Note

Firebase Service Account Keys and sensitive credentials are intentionally excluded from this repository.

Before running the project, configure:

* Firebase Project
* Firebase Database
* Service Account Credentials

---

## 🔮 Future Improvements

* Email Alerts
* SMS Notifications
* Mobile Application
* Cloud Deployment
* Multiple Camera Support
* AI-Based Suspicious Activity Detection
* Real-Time Tracking Dashboard

---

## 📸 Demo


### Project

<img width="578" height="1280" alt="projectfront" src="https://github.com/user-attachments/assets/ea2b6136-164d-47e1-a32b-f021eeee5757" />
<img width="578" height="1280" alt="projectside" src="https://github.com/user-attachments/assets/8acff28c-f172-466f-b2c5-1185187e2a70" />


### Firebase DB

<img width="1437" height="562" alt="image" src="https://github.com/user-attachments/assets/4ebaefa1-6dbd-46a5-8a18-fbe664040f16" />


### Dashboard

<img width="1793" height="877" alt="image" src="https://github.com/user-attachments/assets/446f2bc1-5a37-414f-81c4-8ce8157249a8" />



---

## 👨‍💻 Authors

Developed as a College IoT Project for educational and research purposes.
