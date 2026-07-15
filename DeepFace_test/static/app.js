const video = document.getElementById("camera");
const canvas = document.getElementById("frameCanvas");
const toggleButton = document.getElementById("toggleButton");
const statusDot = document.getElementById("statusDot");
const statusText = document.getElementById("statusText");
const dominantEmotion = document.getElementById("dominantEmotion");
const angryValue = document.getElementById("angryValue");
const angryBar = document.getElementById("angryBar");
const emotionList = document.getElementById("emotionList");
const faceConfidence = document.getElementById("faceConfidence");
const faceRegion = document.getElementById("faceRegion");

const emotions = ["angry", "fear", "sad", "neutral", "happy", "surprise", "disgust"];
const pollIntervalMs = 1000;

let stream = null;
let timer = null;
let analyzing = false;

function setStatus(text, mode = "idle") {
  statusText.textContent = text;
  statusDot.className = `status-dot ${mode}`;
}

function formatPercent(value) {
  const number = Number(value || 0);
  return `${number.toFixed(1)}%`;
}

function renderEmotionList(scores = {}) {
  emotionList.innerHTML = "";

  emotions.forEach((name) => {
    const value = Number(scores[name] || 0);
    const row = document.createElement("div");
    row.className = "emotion-row";
    row.innerHTML = `
      <div class="emotion-label">
        <span>${name}</span>
        <strong>${formatPercent(value)}</strong>
      </div>
      <div class="small-track">
        <div class="small-fill" style="width: ${Math.min(value, 100)}%"></div>
      </div>
    `;
    emotionList.appendChild(row);
  });
}

function renderResult(data) {
  if (data.error) {
    setStatus(data.error, "warn");
    return;
  }

  const angry = Number(data.emotion?.angry || 0);
  dominantEmotion.textContent = data.dominant_emotion || "--";
  angryValue.textContent = formatPercent(angry);
  angryBar.style.width = `${Math.min(angry, 100)}%`;
  faceConfidence.textContent = Number(data.face_confidence || 0).toFixed(3);

  const region = data.region || {};
  faceRegion.textContent =
    typeof region.w === "number" ? `${region.x}, ${region.y}, ${region.w}x${region.h}` : "--";

  renderEmotionList(data.emotion || {});
  setStatus("正在分析", "active");
}

async function analyzeFrame() {
  if (!stream || analyzing || video.readyState < 2) {
    return;
  }

  analyzing = true;
  try {
    const width = video.videoWidth || 640;
    const height = video.videoHeight || 480;
    canvas.width = width;
    canvas.height = height;

    const context = canvas.getContext("2d");
    context.drawImage(video, 0, 0, width, height);
    const image = canvas.toDataURL("image/jpeg", 0.72);

    const response = await fetch("/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ image }),
    });
    const data = await response.json();

    if (!response.ok) {
      setStatus(data.detail || "分析请求失败", "warn");
      return;
    }

    renderResult(data);
  } catch (error) {
    setStatus(error.message || "分析失败", "warn");
  } finally {
    analyzing = false;
  }
}

async function startCamera() {
  if (!navigator.mediaDevices?.getUserMedia) {
    throw new Error("当前浏览器不支持摄像头 API，请使用 Chrome/Safari 并通过 localhost 打开");
  }

  stream = await navigator.mediaDevices.getUserMedia({
    video: { width: { ideal: 960 }, height: { ideal: 540 }, facingMode: "user" },
    audio: false,
  });

  video.srcObject = stream;
  await new Promise((resolve) => {
    if (video.readyState >= 2) {
      resolve();
      return;
    }
    video.onloadedmetadata = resolve;
  });
  await video.play();

  toggleButton.textContent = "停止";
  setStatus("摄像头已启动，正在等待分析结果", "active");
  await analyzeFrame();
  timer = window.setInterval(analyzeFrame, pollIntervalMs);
}

function stopCamera() {
  if (timer) {
    window.clearInterval(timer);
    timer = null;
  }

  if (stream) {
    stream.getTracks().forEach((track) => track.stop());
    stream = null;
  }

  video.srcObject = null;
  toggleButton.textContent = "开始";
  setStatus("摄像头已停止", "idle");
}

toggleButton.addEventListener("click", async () => {
  if (stream) {
    stopCamera();
    return;
  }

  try {
    await startCamera();
  } catch (error) {
    setStatus(error.message || "无法访问摄像头", "warn");
  }
});

renderEmotionList();
