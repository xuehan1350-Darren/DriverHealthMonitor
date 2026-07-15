import base64
import binascii
import io
import re
from pathlib import Path
from typing import Any, Dict, Optional

import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from PIL import Image, UnidentifiedImageError

try:
    from deepface import DeepFace
except ImportError:  # pragma: no cover - startup guard for local setup
    DeepFace = None


app = FastAPI(title="DeepFace Emotion Demo")
BASE_DIR = Path(__file__).resolve().parent


class AnalyzeRequest(BaseModel):
    image: str


DATA_URL_PATTERN = re.compile(r"^data:image/(?:jpeg|jpg|png);base64,", re.IGNORECASE)


def to_jsonable(value: Any) -> Any:
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, dict):
        return {key: to_jsonable(item) for key, item in value.items()}
    if isinstance(value, list):
        return [to_jsonable(item) for item in value]
    return value


def decode_image(data_url: str) -> np.ndarray:
    payload = DATA_URL_PATTERN.sub("", data_url.strip())

    try:
        image_bytes = base64.b64decode(payload, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise HTTPException(status_code=400, detail="Invalid base64 image payload") from exc

    try:
        image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    except (UnidentifiedImageError, OSError) as exc:
        raise HTTPException(status_code=400, detail="Unsupported image payload") from exc

    rgb_frame = np.array(image)
    return rgb_frame[:, :, ::-1]


def first_face_result(result: Any) -> Optional[Dict[str, Any]]:
    if isinstance(result, list) and result:
        first = result[0]
        if isinstance(first, list) and first:
            return first[0]
        if isinstance(first, dict):
            return first
    if isinstance(result, dict):
        return result
    return None


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    with open(BASE_DIR / "templates" / "index.html", "r", encoding="utf-8") as file:
        return file.read()


@app.post("/analyze")
def analyze(request: AnalyzeRequest) -> Dict[str, Any]:
    if DeepFace is None:
        raise HTTPException(
            status_code=503,
            detail="DeepFace is not installed. Run: pip install -r requirements.txt",
        )

    frame = decode_image(request.image)

    try:
        result = DeepFace.analyze(
            img_path=frame,
            actions=["emotion"],
            detector_backend="opencv",
            enforce_detection=False,
            silent=True,
        )
    except Exception as exc:  # DeepFace raises broad exceptions for detector/model issues.
        return {"error": str(exc)}

    face = first_face_result(result)
    if not face or "emotion" not in face:
        return {"error": "No face detected"}

    face_confidence = face.get("face_confidence", 0) or 0
    emotion = to_jsonable(face.get("emotion", {}))
    return {
        "dominant_emotion": face.get("dominant_emotion"),
        "emotion": emotion,
        "region": to_jsonable(face.get("region", {})),
        "face_confidence": to_jsonable(face_confidence),
    }


app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
