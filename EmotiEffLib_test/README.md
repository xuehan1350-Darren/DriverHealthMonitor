# EmotiEffLib Real-Time Emotion Demo

一个简单的本地实时情绪识别 demo。浏览器打开摄像头，前端定时截取视频帧发送给 Python 后端，后端使用 EmotiEffLib 识别人脸情绪，并返回预测情绪和每个情绪的置信度。

## 功能

- 实时摄像头预览
- 顶部显示当前预测情绪
- 显示最高置信度
- 显示 8 类情绪的实时置信度：
  - Anger
  - Contempt
  - Disgust
  - Fear
  - Happiness
  - Neutral
  - Sadness
  - Surprise

## 环境要求

- Python 3.9 或更高版本
- 可以访问摄像头的浏览器
- 首次运行需要联网下载 EmotiEffLib 模型文件

## 安装

在项目目录中创建虚拟环境：

```bash
python3 -m venv .venv
```

激活虚拟环境：

```bash
source .venv/bin/activate
```

安装依赖：

```bash
pip install -r requirements.txt
```

## 运行

启动后端服务：

```bash
uvicorn app:app --host 127.0.0.1 --port 8000
```

然后在浏览器中打开：

```text
http://127.0.0.1:8000
```

浏览器提示摄像头权限时，选择允许。

## 项目结构

```text
.
├── app.py            # FastAPI 后端，负责接收视频帧并调用 EmotiEffLib
├── index.html        # 前端页面，负责摄像头预览和显示情绪结果
├── requirements.txt  # Python 依赖
└── README.md
```

## 接口

### `GET /`

返回前端 HTML 页面。

### `POST /predict`

接收一张视频帧图片，返回识别结果。

返回示例：

```json
{
  "prediction": "Happiness",
  "emotion": "Happiness",
  "confidence": 0.82,
  "scores": [
    { "emotion": "Anger", "confidence": 0.02 },
    { "emotion": "Contempt", "confidence": 0.01 },
    { "emotion": "Disgust", "confidence": 0.0 },
    { "emotion": "Fear", "confidence": 0.04 },
    { "emotion": "Happiness", "confidence": 0.82 },
    { "emotion": "Neutral", "confidence": 0.08 },
    { "emotion": "Sadness", "confidence": 0.02 },
    { "emotion": "Surprise", "confidence": 0.01 }
  ]
}
```

## 常见问题

### 页面显示 `Camera error`

通常是浏览器没有摄像头权限。请检查浏览器地址栏的权限设置，并允许当前页面访问摄像头。

### 页面一直显示 `Unknown`

后端没有检测到人脸。可以尝试：

- 让脸正对摄像头
- 提高光线亮度
- 减少遮挡
- 离摄像头近一点

注意：这个 demo 使用的是简单的人脸检测方式。脸部被口罩、手、头发等遮挡，或者明显侧脸时，可能会检测不到人脸，因此无法输出稳定的情绪结果。

### 第一次识别比较慢

首次运行时，EmotiEffLib 会自动下载模型文件。下载完成后，后续启动会使用本地缓存。

### 端口被占用

如果 `8000` 端口被占用，可以换一个端口：

```bash
uvicorn app:app --host 127.0.0.1 --port 8001
```

然后打开：

```text
http://127.0.0.1:8001
```

## 说明

这个 demo 使用的是 EmotiEffLib 的 ONNX 后端，默认模型为：

```text
enet_b0_8_best_vgaf
```

视频实时识别的方式是：前端从摄像头画面中定时截取单帧图片，后端对每一帧独立做人脸情绪识别。
