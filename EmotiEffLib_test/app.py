from pathlib import Path
from threading import Lock

import cv2
import numpy as np
from fastapi import FastAPI, File, UploadFile
from fastapi.responses import FileResponse, JSONResponse

from emotiefflib.facial_analysis import EmotiEffLibRecognizer


BASE_DIR = Path(__file__).resolve().parent
MODEL_NAME = "enet_b0_8_best_vgaf"
ENGINE = "onnx"
EMOTION_LABELS = [
    "Anger",
    "Contempt",
    "Disgust",
    "Fear",
    "Happiness",
    "Neutral",
    "Sadness",
    "Surprise",
]

app = FastAPI()
recognizer = None
recognizer_lock = Lock()

face_cascade = cv2.CascadeClassifier(
    cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
)


def empty_scores():
    return [{"emotion": label, "confidence": 0.0} for label in EMOTION_LABELS]


def get_recognizer():
    global recognizer
    with recognizer_lock:
        if recognizer is None:
            recognizer = EmotiEffLibRecognizer(engine=ENGINE, model_name=MODEL_NAME)
    return recognizer


def largest_face(image_bgr):
    gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
    faces = face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5)
    if len(faces) == 0:
        return None

    x, y, w, h = max(faces, key=lambda box: box[2] * box[3])
    pad = int(0.15 * max(w, h))
    x1 = max(x - pad, 0)
    y1 = max(y - pad, 0)
    x2 = min(x + w + pad, image_bgr.shape[1])
    y2 = min(y + h + pad, image_bgr.shape[0])
    return image_bgr[y1:y2, x1:x2]


@app.get("/")
def index():
    return FileResponse(BASE_DIR / "index.html")


@app.post("/predict")
async def predict(frame: UploadFile = File(...)):
    data = await frame.read()
    image_array = np.frombuffer(data, np.uint8)
    image_bgr = cv2.imdecode(image_array, cv2.IMREAD_COLOR)
    if image_bgr is None:
        return JSONResponse(
            {
                "prediction": "Invalid image",
                "emotion": "Invalid image",
                "confidence": 0.0,
                "scores": empty_scores(),
            },
            status_code=400,
        )

    face_bgr = largest_face(image_bgr)
    if face_bgr is None:
        return {
            "prediction": "Unknown",
            "emotion": "Unknown",
            "confidence": 0.0,
            "scores": empty_scores(),
        }

    face_rgb = cv2.cvtColor(face_bgr, cv2.COLOR_BGR2RGB)
    model = get_recognizer()
    emotions, scores = model.predict_emotions(face_rgb, logits=False)

    score_values = scores[0]
    labels = [
        model.idx_to_emotion_class[index]
        for index in range(len(score_values))
    ]
    all_scores = [
        {"emotion": label, "confidence": round(float(score), 4)}
        for label, score in zip(labels, score_values)
    ]
    confidence = float(np.max(score_values))
    prediction = emotions[0]

    return {
        "prediction": prediction,
        "emotion": prediction,
        "confidence": round(confidence, 4),
        "scores": all_scores,
    }
