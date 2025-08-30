# app.py
from flask import Flask, jsonify
from flask_cors import CORS
import pymongo
from bson.objectid import ObjectId
from bson.json_util import dumps
import datetime

app = Flask(__name__)
CORS(app)  # allow cross-origin requests from frontend

# MongoDB
client = pymongo.MongoClient("mongodb://localhost:27017/")
db = client["accident_system"]
alerts_col = db["alerts"]
drows_col = db["drowsiness_events"]
latest_accident = db["latest_accident"]
latest_drows = db["latest_drowsiness"]

def doc_to_json(doc):
    if not doc:
        return None
    # Convert ObjectId & datetime to strings for JSON compatibility
    doc = dict(doc)
    if "_id" in doc:
        doc["_id"] = str(doc["_id"])
    for k, v in doc.items():
        if isinstance(v, datetime.datetime):
            doc[k] = v.strftime("%Y-%m-%d %H:%M:%S")
    return doc

from flask import send_from_directory
import os

IMAGE_DIR = os.path.join(os.path.dirname(__file__), "accident_images")
IMAGES_FOLDER = os.path.join(os.getcwd(), "drowsiness_images")

@app.route("/images/<filename>", methods=["GET"])
def serve_image(filename):
    # Check drowsiness images first
    path1 = os.path.join(IMAGES_FOLDER, filename)
    if os.path.exists(path1):
        return send_from_directory(IMAGES_FOLDER, filename)
    
    # Check accident images
    path2 = os.path.join(IMAGE_DIR, filename)
    if os.path.exists(path2):
        return send_from_directory(IMAGE_DIR, filename)
    
    return jsonify({"error": "File not found"}), 404

@app.route("/accident_status", methods=["GET"])
def accident_status():
    latest = latest_accident.find_one(sort=[("timestamp", -1)])  # get most recent
    res = doc_to_json(latest) or {"status": "No data"}
    return jsonify(res)

@app.route("/drowsiness_status", methods=["GET"])
def drowsiness_status():
    latest = latest_drows.find_one(sort=[("timestamp", -1)])  # get most recent
    res = doc_to_json(latest) or {"status": "No data"}
    return jsonify(res)


@app.route("/alerts", methods=["GET"])
def alerts():
    # combine last 10 alerts from both collections sorted by timestamp desc
    items = []
    try:
        for a in alerts_col.find().sort("timestamp", -1).limit(10):
            items.append(doc_to_json(a))
    except Exception:
        pass
    try:
        for d in drows_col.find().sort("timestamp", -1).limit(10):
            items.append(doc_to_json(d))
    except Exception:
        pass

    # sort combined list by timestamp (string -> convert to datetime)
    def parse_ts(it):
        ts = it.get("timestamp")
        try:
            return datetime.datetime.strptime(ts, "%Y-%m-%d %H:%M:%S")
        except Exception:
            return datetime.datetime.min

    items_sorted = sorted([i for i in items if i], key=parse_ts, reverse=True)[:20]
    return jsonify(items_sorted)

@app.route("/alerts/<id>", methods=["GET"])
def alert_detail(id):
    try:
        doc = alerts_col.find_one({"_id": ObjectId(id)})
        if not doc:
            doc = drows_col.find_one({"_id": ObjectId(id)})
        res = doc_to_json(doc)
        if not res:
            return jsonify({"error": "Not found"}), 404
        return jsonify(res)
    except Exception as e:
        return jsonify({"error": str(e)}), 400



@app.route("/", methods=["GET"])
def index():
    return jsonify({"message": "Accident & Drowsiness API", "status": "ok"})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
