import os
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '2'  # Suppress TensorFlow warnings

import cv2
from detection import AccidentDetectionModel
import numpy as np
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import pymongo
from datetime import datetime, timedelta
from flask import Flask, jsonify, send_from_directory
from bson import ObjectId

# -----------------------------
# Load Accident Detection Model
# -----------------------------
model = AccidentDetectionModel("model.json", "model_weights.h5")
font = cv2.FONT_HERSHEY_SIMPLEX

# -----------------------------
# Email Setup
# -----------------------------
sender_email = "vinivinithaa13@gmail.com"
receiver_email = "vinithaa1304@gmail.com"
app_password = "gdjruhzlquvnpfyu"  # Gmail App Password (16 chars)

# -----------------------------
# MongoDB Setup
# -----------------------------
mongo_client = pymongo.MongoClient("mongodb://localhost:27017/")
db = mongo_client["accident_system"]
collection = db["alerts"]

# -----------------------------
# Accident Images Folder
# -----------------------------
image_dir = "accident_images"
os.makedirs(image_dir, exist_ok=True)

# -----------------------------
# Initialize Persistent SMTP Connection
# -----------------------------
def init_smtp():
    try:
        server = smtplib.SMTP_SSL("smtp.gmail.com", 465)
        server.login(sender_email, app_password)
        print("✅ SMTP login successful")
        return server
    except Exception as e:
        print(f"❌ SMTP login failed: {e}")
        return None

smtp_server = init_smtp()

# -----------------------------
# Email Alert Function
# -----------------------------
def send_email_alert(prob, filename):
    if smtp_server is None:
        print("❌ Cannot send email: SMTP server not initialized")
        return None

    msg = MIMEMultipart()
    msg["From"] = sender_email
    msg["To"] = receiver_email
    msg["Subject"] = "🚨 Accident Detected!"
    msg.attach(MIMEText(f"An accident was detected with probability {prob}%.\nTime: {datetime.now()}", "plain"))

    try:
        smtp_server.sendmail(sender_email, receiver_email, msg.as_string())
        print("✅ Email alert sent")
    except Exception as e:
        print(f"❌ Email sending failed: {e}")

    # Save alert to MongoDB
    alert_data = {
        "event": "Accident",
        "probability": prob,
        "timestamp": datetime.now(),
        "image": filename
    }
    result = collection.insert_one(alert_data)
    print("✅ Alert saved to DB")
    return result.inserted_id

# -----------------------------
# Main Video Processing
# -----------------------------
def startapplication():
    video = cv2.VideoCapture(r"C:\Users\Vinithaa\Desktop\Accident-Detection-System\car-crash.mov")

    if not video.isOpened():
        print("❌ Error: Could not open video source")
        return
    
    email_cooldown = timedelta(seconds=10)  # change to 300 in production
    last_email_time = datetime.min

    while True:
        ret, frame = video.read()
        if not ret or frame is None:
            print("⚠️ No frame captured, ending...")
            break

        # Preprocess frame for model
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        roi = cv2.resize(rgb_frame, (250, 250))

        # Model prediction
        pred, prob = model.predict_accident(roi[np.newaxis, :, :])
        
        try:
            prob_val = round(prob[0][0] * 100, 2)
        except:
            prob_val = round(prob * 100, 2)

        print(f"Pred: {pred}, Probability: {prob_val}%")

        if pred == "Accident":
            if datetime.now() - last_email_time > email_cooldown:
                # Save accident frame
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f"accident_{timestamp}_prob{prob_val}.jpg"
                filepath = os.path.join(image_dir, filename)
                cv2.imwrite(filepath, frame)
                print(f"📸 Accident image saved: {filepath}")

                send_email_alert(prob_val, filename)
                last_email_time = datetime.now()

            cv2.rectangle(frame, (0, 0), (400, 40), (0, 0, 0), -1)
            cv2.putText(frame, f"{pred} {prob_val}%", (20, 30), font, 1, (255, 255, 0), 2)

        cv2.imshow("Video", frame)

        if cv2.waitKey(33) & 0xFF == ord("q"):
            break

    video.release()
    cv2.destroyAllWindows()

# -----------------------------
# Flask API
# -----------------------------
app = Flask(__name__)

def serialize_doc(doc):
    doc["_id"] = str(doc["_id"])
    doc["timestamp"] = doc["timestamp"].strftime("%Y-%m-%d %H:%M:%S")
    return doc

@app.route("/alerts", methods=["GET"])
def get_alerts():
    alerts = list(collection.find().sort("timestamp", -1))
    return jsonify([serialize_doc(a) for a in alerts])

@app.route("/alerts/<id>", methods=["GET"])
def get_alert(id):
    alert = collection.find_one({"_id": ObjectId(id)})
    if alert:
        return jsonify(serialize_doc(alert))
    return jsonify({"error": "Alert not found"}), 404

@app.route("/accident_images/<filename>")
def get_image(filename):
    return send_from_directory(image_dir, filename)

# -----------------------------
# Run
# -----------------------------
if __name__ == "__main__":
    try:
        startapplication()
    finally:
        if smtp_server:
            smtp_server.quit()
            print("✅ SMTP server connection closed")
    app.run(port=5000, debug=True)
