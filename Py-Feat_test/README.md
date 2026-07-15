# Driver Emotion Monitor Demo

基于 [`cosanlab/py-feat`](https://github.com/cosanlab/py-feat) 的实时情绪识别 demo。

前端通过浏览器摄像头采集用户画面，按固定频率上传单帧图片到后端；后端使用 Py-Feat `Detectorv2` 分析人脸情绪，并返回各基础情绪置信度、愤怒分数、压力估计和综合情绪标签。

![demo screenshot](./demo-screenshot.png)

## 功能

- 浏览器实时摄像头采集
- FastAPI 后端单帧情绪分析
- 实时显示基础情绪置信度：
  `anger`, `disgust`, `fear`, `happiness`, `sadness`, `surprise`, `neutral`
- 显示 `anger_score`
- 显示演示性压力估计 `stress_proxy`
- 显示综合情绪 `composite.label`
- 自动选择推理设备：CUDA > Apple MPS > CPU

## 环境要求

- Python 3.11+
- 可以访问 Hugging Face，用于首次下载 Py-Feat 模型权重
- 浏览器支持 `getUserMedia`
- 推荐使用 Chrome / Edge / Safari

摄像头权限在 `localhost` / `127.0.0.1` 下可以直接使用；如果部署到远程机器，浏览器通常要求 HTTPS 才能开启摄像头。

## 项目结构

```text
.
├── app.py                 # FastAPI 后端服务
├── requirements.txt       # Python 依赖
├── README.md              # 运行说明
├── demo-screenshot.png    # 页面截图
└── static/
    ├── index.html         # 前端页面
    ├── app.js             # 摄像头采集和接口调用逻辑
    └── styles.css         # 页面样式
```

## 安装

建议先创建虚拟环境：

```bash
python3 -m venv .venv
source .venv/bin/activate
```

安装依赖：

```bash
python3 -m pip install --upgrade pip
python3 -m pip install -r requirements.txt
```

如果你使用 `uv`，也可以这样：

```bash
uv venv --python 3.13
source .venv/bin/activate
uv pip install -r requirements.txt
```

## 启动服务

默认启动在 `8000` 端口：

```bash
python3 -m uvicorn app:app --reload --host 127.0.0.1 --port 8000
```

打开浏览器访问：

```text
http://127.0.0.1:8000
```

如果 `8000` 已被占用，换一个端口即可：

```bash
python3 -m uvicorn app:app --reload --host 127.0.0.1 --port 8020
```

然后访问：

```text
http://127.0.0.1:8020
```

## 使用流程

1. 打开页面。
2. 点击“启动检测”。
3. 浏览器弹出摄像头授权时选择允许。
4. 第一次运行时，后端会初始化 Py-Feat 并下载模型权重，可能需要等待一会儿。
5. 模型加载完成后，页面会持续显示情绪置信度、压力估计和综合情绪。

## API

### 健康检查

```bash
curl http://127.0.0.1:8000/api/health
```

示例返回：

```json
{
  "ok": true,
  "device": "mps",
  "pyfeat_available": true,
  "model_loaded": false,
  "error": null
}
```

`model_loaded` 为 `false` 是正常的。后端采用懒加载，第一次调用 `/api/analyze` 时才会加载 Py-Feat 模型。

### 分析单帧图片

```bash
curl -F frame=@/path/to/frame.jpg http://127.0.0.1:8000/api/analyze
```

示例返回：

```json
{
  "ok": true,
  "device": "mps",
  "latency_ms": 313.4,
  "faces": 1,
  "emotions": {
    "anger": 0.0123,
    "disgust": 0.0021,
    "fear": 0.0312,
    "happiness": 0.105,
    "sadness": 0.041,
    "surprise": 0.008,
    "neutral": 0.8004
  },
  "valence": 0.12,
  "arousal": 0.08,
  "composite": {
    "label": "neutral",
    "top_emotion": "neutral",
    "top_confidence": 0.8004,
    "anger_score": 0.0123,
    "stress_proxy": 0.04
  },
  "note": "stress_proxy is a demo heuristic, not a clinical stress diagnosis."
}
```

## 综合情绪规则

后端直接展示 Py-Feat 输出的基础情绪置信度，同时额外计算两个 demo 指标：

- `anger_score`: 直接取 `anger` 置信度
- `stress_proxy`: 基于 `fear`, `sadness`, `surprise`, `disgust`, `valence`, `arousal` 的合成压力估计

当前综合标签规则在 [app.py](./app.py) 的 `_composite()` 函数中：

- 没有人脸：`no_face`
- 情绪全 0 或无法识别：`unknown`
- 愤怒明显：`angry`
- 压力估计较高：`stressed`
- 快乐明显：`positive`
- 中性最高：`neutral`
- 其他情况：返回最高置信度的基础情绪

`stress_proxy` 只是研究和 demo 用的启发式指标，不是医学诊断，也不能直接作为驾驶安全结论。

## 常见问题

### 首次点击“启动检测”很慢

正常。Py-Feat 第一次会从 Hugging Face 下载模型权重，并初始化 RetinaFace 和 `Detectorv2` 多任务模型。下载完成后会缓存到本机，后续启动会快很多。

如果下载很慢，可以配置 Hugging Face token：

```bash
export HF_TOKEN=your_token_here
```

### 摄像头打不开

检查这些点：

- 浏览器是否允许了摄像头权限
- 是否使用 `http://127.0.0.1:<port>` 或 `http://localhost:<port>` 访问
- 摄像头是否被其他程序占用
- 如果是远程部署，是否启用了 HTTPS

### 端口被占用

换一个端口启动：

```bash
python3 -m uvicorn app:app --reload --host 127.0.0.1 --port 8020
```

### `/api/analyze` 返回 Py-Feat 不可用

先确认依赖安装成功：

```bash
python3 -m pip install -r requirements.txt
python3 - <<'PY'
import feat
import torch
print("feat", feat.__version__)
print("torch", torch.__version__)
PY
```

### 推理速度不够实时

可以从这些地方优化：

- 前端降低采样频率
- 减小上传帧尺寸
- 使用 Apple Silicon MPS 或 NVIDIA CUDA
- 后端保持 `identity_model=None`，避免额外做人脸身份 embedding
- 后续可以改成 WebSocket 或后台队列，避免 HTTP 请求堆积

## 开发说明

后端关键逻辑：

- `get_detector()`：懒加载 Py-Feat `Detectorv2`
- `_image_to_tensor()`：把上传图片转换成 PyTorch tensor
- `_emotion_dict()`：提取并统一基础情绪列名
- `_detected_face_count()`：过滤 Py-Feat 的无脸占位行
- `_composite()`：计算压力估计和综合情绪
- `/api/analyze`：接收图片并返回实时分析结果

前端关键逻辑：

- `navigator.mediaDevices.getUserMedia()` 打开摄像头
- `canvas.toBlob()` 抽取当前视频帧
- `fetch("/api/analyze")` 上传图片
- 根据接口结果更新情绪条、压力估计和综合情绪

## License 注意

本 demo 代码用于原型验证。Py-Feat 本身是 MIT license，但其模型权重可能有独立限制。尤其是部分模型或训练数据有 non-commercial / research-only 条款。用于商业场景前，请检查 Py-Feat 仓库和 Hugging Face model cards 中对应模型的 license。
