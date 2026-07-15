# DeepFace Emotion Demo

这是一个本地实时情绪识别 demo。前端 HTML 通过浏览器摄像头采集视频画面，每 1 秒抽取一帧发送到后端；后端使用 [DeepFace](https://github.com/serengil/deepface) 的 emotion 分析能力返回原始情绪结果。

当前版本重点展示：

- 摄像头实时预览
- 主导情绪 `dominant_emotion`
- `angry` 概率
- DeepFace 原始 emotion 概率列表

当前版本不计算压力分数，也不保存用户视频或图片帧。

## Project Structure

```text
.
├── app.py
├── requirements.txt
├── static
│   ├── app.js
│   └── styles.css
└── templates
    └── index.html
```

## Requirements

- Python 3.9+
- macOS / Linux / Windows 均可本地运行
- 支持摄像头权限的现代浏览器，例如 Chrome、Safari、Edge

本项目已在 Python 3.9.6 上验证。

## Setup

在项目根目录运行：

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

DeepFace 首次分析时会自动下载模型权重到用户目录下的 `.deepface/weights`，第一次请求可能会慢几秒。

## Run

启动后端服务：

```bash
source .venv/bin/activate
uvicorn app:app --host 127.0.0.1 --port 8001
```

浏览器打开：

```text
http://127.0.0.1:8001
```

如果 `8001` 被占用，可以换成其他端口，例如：

```bash
uvicorn app:app --host 127.0.0.1 --port 8010
```

然后打开对应地址。

## How To Use

1. 打开页面后点击“开始”。
2. 浏览器弹出摄像头权限时选择允许。
3. 面对摄像头，等待页面刷新情绪识别结果。
4. 页面会展示 `dominant_emotion`、`angry` 概率、完整 emotion 概率、检测到的人脸区域和置信度。

## API

### `GET /`

返回前端页面。

### `POST /analyze`

请求体：

```json
{
  "image": "data:image/jpeg;base64,..."
}
```

成功响应示例：

```json
{
  "dominant_emotion": "happy",
  "emotion": {
    "angry": 0.0,
    "disgust": 0.0,
    "fear": 0.0,
    "happy": 99.9,
    "sad": 0.0,
    "surprise": 0.0,
    "neutral": 0.1
  },
  "region": {
    "x": 339,
    "y": 218,
    "w": 768,
    "h": 768
  },
  "face_confidence": 0.92
}
```

失败响应示例：

```json
{
  "error": "No face detected"
}
```

## Troubleshooting

### 页面显示 `Permission denied`

浏览器或系统拒绝了摄像头权限。

macOS 可以检查：

```text
系统设置 -> 隐私与安全性 -> 摄像头
```

确认正在使用的浏览器或 Codex App 已获得摄像头权限，然后刷新页面重试。

### 后端提示 OpenCV cascade 文件缺失

DeepFace 的 `opencv` 检测器依赖 OpenCV 4.x 自带的 Haar cascade 文件。本项目在 `requirements.txt` 中固定了：

```text
opencv-python>=4.5.5.64,<5
```

如果仍然报错，重新安装依赖：

```bash
source .venv/bin/activate
pip install --force-reinstall "opencv-python>=4.5.5.64,<5"
```

### 后端提示需要 `tf-keras`

DeepFace 在 TensorFlow 2.16+ / Keras 3 环境下需要 `tf-keras`。本项目已在 `requirements.txt` 中包含该依赖：

```text
tf-keras>=2.20.0
```

重新安装依赖即可：

```bash
source .venv/bin/activate
pip install -r requirements.txt
```

### 首次识别很慢

首次调用 DeepFace 会下载并加载 emotion 模型权重，这是正常现象。后续请求会明显更快。

## Implementation Notes

- 后端入口是 `app.py`，使用 FastAPI。
- 前端入口是 `templates/index.html`。
- 摄像头和轮询逻辑在 `static/app.js`。
- 当前每 1 秒发送一帧到 `/analyze`。
- 后端调用：

```python
DeepFace.analyze(
    img_path=frame,
    actions=["emotion"],
    detector_backend="opencv",
    enforce_detection=False,
    silent=True,
)
```

- 图片帧只在内存中处理，不写入磁盘。
