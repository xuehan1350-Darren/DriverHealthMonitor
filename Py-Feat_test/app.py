from __future__ import annotations

import io
import time
from dataclasses import dataclass
from threading import Lock
from typing import Any

import numpy as np
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image, ImageOps


app = FastAPI(title="Driver Emotion Monitor Demo")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


BASE_EMOTIONS = ["anger", "disgust", "fear", "happiness", "sadness", "surprise", "neutral"]


@dataclass
class ModelState:
    detector: Any | None = None
    torch: Any | None = None
    device: str = "cpu"
    error: str | None = None


state = ModelState()
model_lock = Lock()
inference_lock = Lock()


def _select_device(torch_module: Any) -> str:
    if torch_module.cuda.is_available():
        return "cuda"
    if getattr(torch_module.backends, "mps", None) and torch_module.backends.mps.is_available():
        return "mps"
    return "cpu"


def get_detector() -> ModelState:
    if state.detector is not None or state.error is not None:
        return state

    with model_lock:
        if state.detector is not None or state.error is not None:
            return state
        try:
            import torch
            from feat import Detectorv2

            state.torch = torch
            state.device = _select_device(torch)
            # Identity embeddings are not needed for emotion monitoring and slow
            # down inference, so keep them off for the live demo.
            state.detector = Detectorv2(device=state.device, identity_model=None)
        except Exception as exc:  # pragma: no cover - depends on local model env
            state.error = str(exc)
    return state


def _image_to_tensor(image_bytes: bytes, torch_module: Any) -> Any:
    image = Image.open(io.BytesIO(image_bytes))
    image = ImageOps.exif_transpose(image).convert("RGB")

    # Keep live requests light. The frontend also sends a reduced canvas frame,
    # but this caps unusually large uploads from external clients.
    image.thumbnail((640, 640), Image.Resampling.LANCZOS)
    array = np.asarray(image, dtype=np.uint8).copy()
    tensor = torch_module.from_numpy(array).permute(2, 0, 1).unsqueeze(0)
    return tensor.contiguous()


def _emotion_dict(fex: Any) -> dict[str, float]:
    values = {emotion: 0.0 for emotion in BASE_EMOTIONS}
    if len(fex) == 0:
        return values

    row = fex.iloc[0]
    for col in getattr(fex, "emotion_columns", []) or []:
        key = str(col).lower()
        key = key.removeprefix("emotion_").removeprefix("emo_")
        if key == "happy":
            key = "happiness"
        elif key == "sad":
            key = "sadness"
        elif key == "angry":
            key = "anger"
        if key in values:
            value = row.get(col, 0.0)
            values[key] = float(0.0 if np.isnan(value) else value)
    return values


def _optional_value(fex: Any, name: str) -> float | None:
    if len(fex) == 0 or name not in fex.columns:
        return None
    value = fex.iloc[0].get(name)
    if value is None or np.isnan(value):
        return None
    return float(value)


def _detected_face_count(fex: Any) -> int:
    if len(fex) == 0:
        return 0
    if "FaceScore" not in fex.columns:
        return int(len(fex))
    scores = fex["FaceScore"].fillna(0).astype(float)
    return int((scores > 0).sum())


def _composite(
    emotions: dict[str, float],
    valence: float | None,
    arousal: float | None,
    face_count: int,
) -> dict[str, Any]:
    if face_count == 0 or sum(emotions.values()) <= 1e-6:
        return {
            "label": "no_face" if face_count == 0 else "unknown",
            "top_emotion": None,
            "top_confidence": 0.0,
            "anger_score": 0.0,
            "stress_proxy": 0.0,
        }

    anger_score = emotions["anger"]
    negative_emotion_pressure = (
        0.42 * emotions["fear"]
        + 0.28 * emotions["sadness"]
        + 0.18 * emotions["surprise"]
        + 0.12 * emotions["disgust"]
    )

    stress_proxy = negative_emotion_pressure
    if valence is not None:
        stress_proxy += 0.25 * max(0.0, -valence)
    if arousal is not None:
        stress_proxy += 0.20 * max(0.0, arousal)
    stress_proxy = float(max(0.0, min(1.0, stress_proxy)))

    top_emotion = max(emotions.items(), key=lambda item: item[1])
    if anger_score >= 0.45 and anger_score >= stress_proxy * 0.85:
        label = "angry"
    elif stress_proxy >= 0.45:
        label = "stressed"
    elif top_emotion[0] == "happiness" and top_emotion[1] >= 0.35:
        label = "positive"
    elif top_emotion[0] == "neutral":
        label = "neutral"
    else:
        label = top_emotion[0]

    return {
        "label": label,
        "top_emotion": top_emotion[0],
        "top_confidence": round(float(top_emotion[1]), 4),
        "anger_score": round(float(anger_score), 4),
        "stress_proxy": round(stress_proxy, 4),
    }


@app.get("/")
def index() -> FileResponse:
    return FileResponse("static/index.html")


@app.get("/api/health")
def health() -> dict[str, Any]:
    pyfeat_available = True
    pyfeat_error = None
    try:
        import importlib.util

        pyfeat_available = importlib.util.find_spec("feat") is not None
    except Exception as exc:  # pragma: no cover - defensive only
        pyfeat_available = False
        pyfeat_error = str(exc)

    return {
        "ok": pyfeat_available and state.error is None,
        "device": state.device,
        "pyfeat_available": pyfeat_available,
        "model_loaded": state.detector is not None,
        "error": state.error or pyfeat_error,
    }


@app.post("/api/analyze")
async def analyze_frame(frame: UploadFile = File(...)) -> dict[str, Any]:
    model = get_detector()
    if model.error or model.detector is None or model.torch is None:
        raise HTTPException(
            status_code=503,
            detail=(
                "Py-Feat model is not available. Install dependencies with "
                "`python -m pip install -r requirements.txt`. "
                f"Original error: {model.error}"
            ),
        )

    image_bytes = await frame.read()
    started = time.perf_counter()
    try:
        tensor = _image_to_tensor(image_bytes, model.torch)
        # Keep one inference active at a time; this avoids overloading CPU/GPU
        # when the browser sends frames faster than the model can process.
        with inference_lock, model.torch.inference_mode():
            fex = model.detector.detect(
                tensor,
                data_type="tensor",
                batch_size=1,
                progress_bar=False,
                face_detection_threshold=0.5,
            )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    emotions = _emotion_dict(fex)
    valence = _optional_value(fex, "valence")
    arousal = _optional_value(fex, "arousal")
    face_count = _detected_face_count(fex)
    composite = _composite(emotions, valence, arousal, face_count)

    return {
        "ok": True,
        "device": model.device,
        "latency_ms": round((time.perf_counter() - started) * 1000, 1),
        "faces": face_count,
        "emotions": {key: round(value, 4) for key, value in emotions.items()},
        "valence": None if valence is None else round(valence, 4),
        "arousal": None if arousal is None else round(arousal, 4),
        "composite": composite,
        "note": "stress_proxy is a demo heuristic, not a clinical stress diagnosis.",
    }


app.mount("/static", StaticFiles(directory="static"), name="static")
