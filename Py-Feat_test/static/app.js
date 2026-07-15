const video = document.querySelector("#video");
const canvas = document.querySelector("#capture");
const statusEl = document.querySelector("#status");
const startBtn = document.querySelector("#startBtn");
const stopBtn = document.querySelector("#stopBtn");
const rateSelect = document.querySelector("#rateSelect");
const barsEl = document.querySelector("#emotionBars");

const summaryLabel = document.querySelector("#summaryLabel");
const stressScore = document.querySelector("#stressScore");
const angerScore = document.querySelector("#angerScore");
const latency = document.querySelector("#latency");
const valenceMeter = document.querySelector("#valenceMeter");
const arousalMeter = document.querySelector("#arousalMeter");
const valenceText = document.querySelector("#valenceText");
const arousalText = document.querySelector("#arousalText");

const emotionLabels = {
  anger: "愤怒",
  disgust: "厌恶",
  fear: "恐惧",
  happiness: "快乐",
  sadness: "悲伤",
  surprise: "惊讶",
  neutral: "中性",
};

let stream = null;
let timer = null;
let busy = false;

function setStatus(text, mode = "idle") {
  statusEl.textContent = text;
  statusEl.dataset.mode = mode;
}

function pct(value) {
  return `${Math.round((Number(value) || 0) * 100)}%`;
}

function createBars() {
  barsEl.innerHTML = "";
  Object.entries(emotionLabels).forEach(([key, label]) => {
    const row = document.createElement("div");
    row.className = "bar-row";
    row.innerHTML = `
      <span>${label}</span>
      <div class="bar-track"><div class="bar-fill" data-key="${key}"></div></div>
      <strong data-value="${key}">0%</strong>
    `;
    barsEl.appendChild(row);
  });
}

function updateResult(result) {
  const emotions = result.emotions || {};
  Object.keys(emotionLabels).forEach((key) => {
    const value = Number(emotions[key] || 0);
    const fill = document.querySelector(`.bar-fill[data-key="${key}"]`);
    const label = document.querySelector(`[data-value="${key}"]`);
    fill.style.width = pct(value);
    label.textContent = pct(value);
  });

  summaryLabel.textContent = result.composite?.label || "--";
  stressScore.textContent = pct(result.composite?.stress_proxy);
  angerScore.textContent = pct(result.composite?.anger_score);
  latency.textContent = `${result.latency_ms ?? "--"} ms`;

  const valence = result.valence ?? 0;
  const arousal = result.arousal ?? 0;
  valenceMeter.value = valence;
  arousalMeter.value = arousal;
  valenceText.textContent = result.valence == null ? "--" : valence.toFixed(2);
  arousalText.textContent = result.arousal == null ? "--" : arousal.toFixed(2);

  const faces = result.faces ?? 0;
  setStatus(faces > 0 ? `检测到 ${faces} 张脸` : "未检测到人脸", faces > 0 ? "ok" : "warn");
}

function captureBlob() {
  const ctx = canvas.getContext("2d", { willReadFrequently: false });
  const ratio = video.videoWidth / video.videoHeight || 4 / 3;
  canvas.width = 480;
  canvas.height = Math.round(480 / ratio);
  ctx.drawImage(video, 0, 0, canvas.width, canvas.height);

  return new Promise((resolve) => {
    canvas.toBlob(resolve, "image/jpeg", 0.72);
  });
}

async function analyzeOnce() {
  if (busy || !stream || video.readyState < 2) return;
  busy = true;

  try {
    const blob = await captureBlob();
    if (!blob) return;

    const body = new FormData();
    body.append("frame", blob, "frame.jpg");
    const response = await fetch("/api/analyze", { method: "POST", body });
    const result = await response.json();

    if (!response.ok) {
      throw new Error(result.detail || "后端分析失败");
    }
    updateResult(result);
  } catch (error) {
    setStatus(error.message, "error");
  } finally {
    busy = false;
  }
}

async function start() {
  createBars();
  setStatus("正在打开摄像头...", "idle");
  stream = await navigator.mediaDevices.getUserMedia({
    video: { width: { ideal: 960 }, height: { ideal: 720 }, facingMode: "user" },
    audio: false,
  });
  video.srcObject = stream;
  await video.play();

  startBtn.disabled = true;
  stopBtn.disabled = false;
  setStatus("模型首次加载可能需要下载权重", "idle");

  await analyzeOnce();
  timer = window.setInterval(analyzeOnce, Number(rateSelect.value));
}

function stop() {
  if (timer) window.clearInterval(timer);
  timer = null;
  if (stream) stream.getTracks().forEach((track) => track.stop());
  stream = null;
  video.srcObject = null;
  startBtn.disabled = false;
  stopBtn.disabled = true;
  setStatus("已停止", "idle");
}

rateSelect.addEventListener("change", () => {
  if (!timer) return;
  window.clearInterval(timer);
  timer = window.setInterval(analyzeOnce, Number(rateSelect.value));
});

startBtn.addEventListener("click", () => {
  start().catch((error) => setStatus(error.message, "error"));
});
stopBtn.addEventListener("click", stop);

createBars();
