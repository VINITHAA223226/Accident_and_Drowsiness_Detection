# drowsiness_detection.py
import os
import cv2
import numpy as np
from keras.models import load_model
from pygame import mixer
import smtplib
from email.message import EmailMessage
from pymongo import MongoClient
import datetime
import time

# ---------------------------- Email Alert Function ----------------------------
SENDER_EMAIL = "vinivinithaa13@gmail.com"
SENDER_PASSWORD = "gdjruhzlquvnpfyu"
RECEIVER_EMAIL = "vinithaa1304@gmail.com"

def send_email_alert():
    msg = EmailMessage()
    msg['Subject'] = "Drowsiness Alert!"
    msg['From'] = SENDER_EMAIL
    msg['To'] = RECEIVER_EMAIL
    msg.set_content("Warning: Drowsiness detected. Please take a break!")

    try:
        with smtplib.SMTP_SSL('smtp.gmail.com', 465) as smtp:
            smtp.login(SENDER_EMAIL, SENDER_PASSWORD)
            smtp.send_message(msg)
        print("✅ Email alert sent!")
    except Exception as e:
        print("❌ Error sending email:", e)

# ---------------------------- MongoDB Connection ----------------------------
client = MongoClient("mongodb://localhost:27017/")
db = client['accident_system']
drowsiness_history = db['drowsiness_events']    # keep history
latest_drowsiness = db['latest_drowsiness']     # upsert latest

# ---------------------------- Initialization ----------------------------
mixer.init()
script_dir = os.path.dirname(os.path.abspath(__file__))
sound_path = os.path.join(script_dir, 'alarm.wav')
sound = None
try:
    sound = mixer.Sound(sound_path)
except Exception as e:
    print("Could not load alarm.wav:", e)

# Haar cascades
face = cv2.CascadeClassifier(os.path.join(script_dir, 'haar cascade files', 'haarcascade_frontalface_alt.xml'))
leye = cv2.CascadeClassifier(os.path.join(script_dir, 'haar cascade files', 'haarcascade_lefteye_2splits.xml'))
reye = cv2.CascadeClassifier(os.path.join(script_dir, 'haar cascade files', 'haarcascade_righteye_2splits.xml'))

# Labels & model
lbl_list = ['Closed','Open']
model = load_model(os.path.join(script_dir, 'models', 'cnnCat2.h5'))

# ---------------------------- Helper logging functions ----------------------------
def log_drowsiness(score, frame=None):
    ts = datetime.datetime.now()
    image_filename = None

    # Save snapshot if provided
    if frame is not None:
        images_dir = os.path.join(os.getcwd(), "drowsiness_images")
        os.makedirs(images_dir, exist_ok=True)
        image_filename = f"drowsy_{ts.strftime('%Y%m%d_%H%M%S')}.jpg"
        image_path = os.path.join(images_dir, image_filename)
        try:
            cv2.imwrite(image_path, frame)
        except Exception as e:
            print("Error saving drowsiness snapshot:", e)

    # Insert historical event
    try:
        doc = {"timestamp": ts, "score": score}
        if image_filename:
            doc["image"] = image_filename  # store only filename
        drowsiness_history.insert_one(doc)
    except Exception as e:
        print("Error inserting drowsiness history:", e)

    # Upsert latest status
    try:
        latest_doc = {"event": "Drowsiness", "score": score, "timestamp": ts}
        if image_filename:
            latest_doc["image"] = image_filename
        latest_drowsiness.update_one(
            {"event": "Drowsiness"},
            {"$set": latest_doc},
            upsert=True
        )
    except Exception as e:
        print("Error upserting latest drowsiness:", e)


# ---------------------------- Main Loop (keeps window + logging) ----------------------------
def start_detection(camera_index=0):
    cap = cv2.VideoCapture(camera_index)
    if not cap.isOpened():
        print("❌ Could not open camera:", camera_index)
        return

    font = cv2.FONT_HERSHEY_COMPLEX_SMALL
    score = 0
    thicc = 2
    rpred = [99]
    lpred = [99]
    email_sent = False
    email_cooldown = 60  # seconds between emails for repeated drowsiness events
    last_email_time = 0

    while True:
        ret, frame = cap.read()
        if not ret:
            print("⚠️ Frame read failed, exiting loop")
            break

        height, width = frame.shape[:2]
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

        faces = face.detectMultiScale(gray, minNeighbors=5, scaleFactor=1.1, minSize=(25,25))
        left_eye = leye.detectMultiScale(gray)
        right_eye = reye.detectMultiScale(gray)

        cv2.rectangle(frame, (0, height-50), (200, height), (0,0,0), thickness=cv2.FILLED)

        for (x,y,w,h) in faces:
            cv2.rectangle(frame, (x,y), (x+w,y+h), (100,100,100), 1)

        # Right eye prediction
        rpred = [99]
        for (x,y,w,h) in right_eye:
            try:
                r_eye = frame[y:y+h, x:x+w]
                r_eye = cv2.cvtColor(r_eye, cv2.COLOR_BGR2GRAY)
                r_eye = cv2.resize(r_eye, (24,24))
                r_eye = r_eye/255.0
                r_eye = r_eye.reshape(1,24,24,1)
                pred = model.predict(r_eye)
                rpred = [int(np.argmax(pred, axis=1)[0])]
            except Exception as e:
                print("Right eye predict error:", e)
            break

        # Left eye prediction
        lpred = [99]
        for (x,y,w,h) in left_eye:
            try:
                l_eye = frame[y:y+h, x:x+w]
                l_eye = cv2.cvtColor(l_eye, cv2.COLOR_BGR2GRAY)
                l_eye = cv2.resize(l_eye, (24,24))
                l_eye = l_eye/255.0
                l_eye = l_eye.reshape(1,24,24,1)
                pred = model.predict(l_eye)
                lpred = [int(np.argmax(pred, axis=1)[0])]
            except Exception as e:
                print("Left eye predict error:", e)
            break

        # Update score logic
        if rpred[0] == 0 and lpred[0] == 0:
            score += 1
            cv2.putText(frame, "Closed", (10, height-20), font, 1, (255,255,255), 1, cv2.LINE_AA)
        else:
            score -= 1
            cv2.putText(frame, "Open", (10, height-20), font, 1, (255,255,255), 1, cv2.LINE_AA)

        if score < 0:
            score = 0

        cv2.putText(frame, 'Score:' + str(score), (100, height-20), font, 1, (255,255,255), 1, cv2.LINE_AA)

        # Drowsiness detected threshold
        if score > 15:
            # Save image and play alarm
            log_drowsiness(score, frame=frame)
            try:
                if sound:
                    sound.play()
            except Exception:
                pass

            now_ts = time.time()
            if not email_sent or (now_ts - last_email_time) > email_cooldown:
                try:
                    send_email_alert()
                    email_sent = True
                    last_email_time = now_ts
                except Exception as e:
                    print("Error sending drowsiness email:", e)

            thicc = thicc+2 if thicc<16 else thicc-2
            thicc = max(thicc, 2)
            cv2.rectangle(frame, (0,0), (width, height), (0,0,255), thicc)
        else:
            # Update latest doc even when not drowsy so dashboard can show current score
            try:
                latest_drowsiness.update_one(
                    {"event": "Drowsiness"},
                    {"$set": {"event": "Drowsiness", "score": score, "timestamp": datetime.datetime.now()}},
                    upsert=True
                )
            except Exception as e:
                print("Error updating latest score:", e)
            email_sent = False

        cv2.imshow("Drowsiness Detection - Camera", frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

    cap.release()
    cv2.destroyAllWindows()

if __name__ == "__main__":
    start_detection(0)
