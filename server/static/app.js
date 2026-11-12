// Antigravity Voice Chat Client Logic

let socket = null;
const connectionStatus = document.getElementById("connectionStatus");
const statusDot = connectionStatus.querySelector(".status-dot");
const statusLabel = connectionStatus.querySelector(".status-label");

const engineStatusBadge = document.getElementById("engineStatusBadge");
const activeTranscript = document.getElementById("activeTranscript");
const waveVisualizer = document.getElementById("waveVisualizer");
const lastSpokenContent = document.getElementById("lastSpokenContent");

const btnStop = document.getElementById("btnStop");
const btnReplay = document.getElementById("btnReplay");

const toggleAutoSpeak = document.getElementById("toggleAutoSpeak");
const toggleAutoDetect = document.getElementById("toggleAutoDetect");
const toggleCleanCode = document.getElementById("toggleCleanCode");
const selectVoice = document.getElementById("selectVoice");
const sliderRate = document.getElementById("sliderRate");
const rateValue = document.getElementById("rateValue");

const manualTextInput = document.getElementById("manualTextInput");
const btnManualSpeak = document.getElementById("btnManualSpeak");

function connectWebSocket() {
  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  const wsUrl = `${protocol}//${window.location.host}/ws`;

  socket = new WebSocket(wsUrl);

  socket.onopen = () => {
    statusDot.className = "status-dot connected";
    statusLabel.textContent = "Ulangan";
  };

  socket.onmessage = (event) => {
    try {
      const data = JSON.parse(event.data);
      if (data.type === "status") {
        updateUI(data);
      }
    } catch (e) {
      console.error("WS Parse error", e);
    }
  };

  socket.onclose = () => {
    statusDot.className = "status-dot disconnected";
    statusLabel.textContent = "Ulanish uzildi (Qayta ulanmoqda...)";
    setTimeout(connectWebSocket, 2000);
  };
}

function updateUI(data) {
  // Update state badge
  if (data.state === "speaking") {
    engineStatusBadge.textContent = "O‘qilmoqda...";
    engineStatusBadge.className = "badge speaking";
    waveVisualizer.classList.add("active");
  } else if (data.state === "generating") {
    engineStatusBadge.textContent = "Ovoz generatsiya qilinmoqda...";
    engineStatusBadge.className = "badge generating";
    waveVisualizer.classList.remove("active");
  } else {
    engineStatusBadge.textContent = "Kutish holatida";
    engineStatusBadge.className = "badge";
    waveVisualizer.classList.remove("active");
  }

  // Update transcript
  if (data.active_transcript) {
    const filename = data.active_transcript.split("/").slice(-4).join("/");
    activeTranscript.textContent = filename || "Aniqlanmoqda";
  }

  // Update last spoken
  if (data.last_spoken) {
    lastSpokenContent.textContent = data.last_spoken;
  }

  // Update settings inputs if not focused
  if (document.activeElement !== selectVoice) {
    selectVoice.value = data.voice;
  }
  if (document.activeElement !== sliderRate) {
    sliderRate.value = data.rate;
    updateRateLabel(data.rate);
  }
  toggleAutoSpeak.checked = data.auto_speak;
  toggleAutoDetect.checked = data.auto_detect_lang;
}

function updateRateLabel(val) {
  const mult = (1 + val / 100).toFixed(2);
  const sign = val >= 0 ? "+" : "";
  rateValue.textContent = `${mult}x (${sign}${val}%)`;
}

async function sendSettings() {
  const payload = {
    auto_speak: toggleAutoSpeak.checked,
    auto_detect_lang: toggleAutoDetect.checked,
    clean_code: toggleCleanCode.checked,
    voice: selectVoice.value,
    rate: parseInt(sliderRate.value, 10)
  };

  try {
    await fetch("/api/settings", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
  } catch (e) {
    console.error("Save settings error", e);
  }
}

// Event Listeners
btnStop.addEventListener("click", async () => {
  await fetch("/api/stop", { method: "POST" });
});

btnReplay.addEventListener("click", async () => {
  await fetch("/api/replay", { method: "POST" });
});

toggleAutoSpeak.addEventListener("change", sendSettings);
toggleAutoDetect.addEventListener("change", sendSettings);
toggleCleanCode.addEventListener("change", sendSettings);
selectVoice.addEventListener("change", sendSettings);

sliderRate.addEventListener("input", (e) => {
  updateRateLabel(e.target.value);
});
sliderRate.addEventListener("change", sendSettings);

btnManualSpeak.addEventListener("click", async () => {
  const text = manualTextInput.value.trim();
  if (!text) return;
  await fetch("/api/speak", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text })
  });
});

manualTextInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter") {
    btnManualSpeak.click();
  }
});

// Initialize
connectWebSocket();
