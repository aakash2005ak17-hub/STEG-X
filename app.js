
"use strict";

/* =========================================
   STEG-X BACKEND CONNECTION
========================================= */

const API_BASE = "https://steg-x.onrender.com";

/* =========================================
   STEG-X PREMIUM SOUND ENGINE
========================================= */

const SoundFX = (() => {
  let context = null;
  let enabled = true;

  function init() {
    if (!context) {
      const AudioContext =
        window.AudioContext || window.webkitAudioContext;

      if (AudioContext) context = new AudioContext();
    }

    if (context && context.state === "suspended") {
      context.resume();
    }
  }

  function tone(frequency, duration, type = "sine", volume = 0.045, delay = 0) {
    if (!enabled) return;

    init();
    if (!context) return;

    const oscillator = context.createOscillator();
    const gain = context.createGain();
    const start = context.currentTime + delay;

    oscillator.type = type;
    oscillator.frequency.setValueAtTime(frequency, start);

    gain.gain.setValueAtTime(0.001, start);
    gain.gain.exponentialRampToValueAtTime(volume, start + 0.015);
    gain.gain.exponentialRampToValueAtTime(0.001, start + duration);

    oscillator.connect(gain);
    gain.connect(context.destination);

    oscillator.start(start);
    oscillator.stop(start + duration + 0.02);
  }

  function click() {
    tone(850, 0.07, "sine", 0.025);
  }

  function upload() {
    tone(420, 0.12, "triangle", 0.04);
    tone(680, 0.16, "sine", 0.035, 0.10);
  }

  function scanning() {
    tone(330, 0.18, "sawtooth", 0.018);
    tone(440, 0.18, "sine", 0.025, 0.20);
    tone(550, 0.22, "sine", 0.025, 0.40);
  }

  function success() {
    tone(523, 0.15, "sine", 0.04);
    tone(659, 0.15, "sine", 0.04, 0.13);
    tone(784, 0.28, "sine", 0.045, 0.26);
  }

  function error() {
    tone(220, 0.22, "triangle", 0.045);
    tone(165, 0.28, "triangle", 0.04, 0.18);
  }

  function toggle() {
    enabled = !enabled;
    return enabled;
  }

  return {
    init,
    click,
    upload,
    scanning,
    success,
    error,
    toggle,
    isEnabled: () => enabled
  };
})();

/* =========================================
   APPLICATION STATE
========================================= */

const $ = (id) => document.getElementById(id);

const state = {
  module: "image",
  mode: "encode",
  file: null,
  payload: null,
  downloadUrl: null
};

const modules = {
  image: {
    title: "Image Lab",
    kicker: "IMAGE STEGANOGRAPHY",
    desc: "Hide or recover files inside PNG and JPEG images.",
    accept: "image/png,image/jpeg,.jpg,.jpeg,.png",
    label: "Carrier image"
  },
  audio: {
    title: "Audio Lab",
    kicker: "AUDIO STEGANOGRAPHY",
    desc: "Work with WAV audio carriers.",
    accept: "audio/wav,.wav",
    label: "Audio carrier"
  },
  video: {
    title: "Video Lab",
    kicker: "VIDEO STEGANOGRAPHY",
    desc: "Experimental video payload operations.",
    accept: "video/*,.avi,.mp4",
    label: "Video carrier"
  },
  document: {
    title: "Document Lab",
    kicker: "DOCUMENT STEGANOGRAPHY",
    desc: "Work with PDF document carriers.",
    accept: "application/pdf,.pdf",
    label: "PDF carrier"
  },
  text: {
    title: "Text Lab",
    kicker: "TEXT STEGANOGRAPHY",
    desc: "Hide and extract text using invisible Unicode characters.",
    accept: ".txt,text/plain",
    label: "Text carrier"
  },
  network: {
    title: "Network Lab",
    kicker: "NETWORK STEGANOGRAPHY",
    desc: "Experimental PCAP payload operations.",
    accept: ".pcap,.pcapng",
    label: "PCAP carrier"
  },
  forensics: {
    title: "Forensic Lab",
    kicker: "DIGITAL FORENSICS",
    desc: "Analyze hashes, entropy and file signatures.",
    accept: "*/*",
    label: "Evidence file"
  }
};

/* =========================================
   SOUND CONTROL
========================================= */

function createSoundControl() {
  const header = document.querySelector(".topbar");

  if (!header || $("sound-toggle")) return;

  const button = document.createElement("button");

  button.id = "sound-toggle";
  button.type = "button";
  button.textContent = "SOUND ON";
  button.setAttribute("aria-label", "Toggle sound effects");

  button.style.cssText = `
    background: transparent;
    color: var(--yellow, #FFC928);
    border: 1px solid var(--yellow, #FFC928);
    padding: 9px 13px;
    font-size: 10px;
    letter-spacing: 1px;
    cursor: pointer;
    margin-left: auto;
    transition: 0.25s ease;
  `;

  button.addEventListener("click", () => {
    const enabled = SoundFX.toggle();

    button.textContent = enabled ? "SOUND ON" : "SOUND OFF";
    button.style.opacity = enabled ? "1" : "0.55";

    if (enabled) SoundFX.click();
  });

  header.appendChild(button);
}

/* =========================================
   RESULT DISPLAY
========================================= */

function showResult(title, description, isError = false) {
  const result = $("result");

  if (!result) return;

  result.classList.remove("hidden");
  result.dataset.status = isError ? "error" : "success";

  if ($("result-title")) {
    $("result-title").textContent = title;
  }

  if ($("result-desc")) {
    $("result-desc").textContent = description;
  }

  if (isError) {
    SoundFX.error();
  } else {
    SoundFX.success();
  }
}

function showError(message) {
  showResult(
    "Operation failed",
    message || "Something went wrong.",
    true
  );
}

/* =========================================
   DOWNLOAD MANAGEMENT
========================================= */

function clearDownload() {
  if (state.downloadUrl) {
    URL.revokeObjectURL(state.downloadUrl);
    state.downloadUrl = null;
  }

  const link = $("download-link");

  if (link) {
    link.removeAttribute("href");
    link.classList.add("hidden");
  }
}

function setDownload(blob, filename) {
  clearDownload();

  state.downloadUrl = URL.createObjectURL(blob);

  const link = $("download-link");

  if (!link) return;

  link.href = state.downloadUrl;
  link.download = filename;
  link.textContent = "Download recovered file";
  link.classList.remove("hidden");
}

/* =========================================
   MODULE SELECTION
========================================= */

function selectModule(name) {
  if (!modules[name]) return;

  state.module = name;
  state.file = null;
  state.payload = null;

  clearDownload();

  const config = modules[name];

  if ($("module-title")) {
    $("module-title").textContent = config.title;
  }

  if ($("module-kicker")) {
    $("module-kicker").textContent = config.kicker;
  }

  if ($("module-desc")) {
    $("module-desc").textContent = config.desc;
  }

  if ($("file-input")) {
    $("file-input").value = "";
    $("file-input").accept = config.accept;
  }

  if ($("file-name")) {
    $("file-name").textContent = "No file selected";
  }

  if ($("file-label")) {
    $("file-label").textContent = config.label;
  }

  if ($("payload-input")) {
    $("payload-input").value = "";
  }

  if ($("text-input")) {
    $("text-input").value = "";
  }

  if ($("message-input")) {
    $("message-input").value = "";
  }

  document.querySelectorAll("[data-module]").forEach((button) => {
    button.classList.toggle(
      "active",
      button.dataset.module === name
    );
  });

  if ($("result")) {
    $("result").classList.add("hidden");
  }

  if (name === "forensics") {
    updateMode("analyze");
  } else {
    updateMode("encode");
  }

  if ($("notice")) {
    $("notice").textContent =
      name === "image"
        ? "JPEG and PNG support depends on the backend encoding method. Compression and resizing can damage hidden data."
        : "Some modules use experimental or legacy encoding methods. Always test with a copy of your original file.";
  }

  SoundFX.click();
}

/* =========================================
   MODE CONTROL
========================================= */

function updateMode(mode) {
  if (!["encode", "decode", "analyze"].includes(mode)) return;

  if (state.module === "forensics") {
    mode = "analyze";
  } else if (mode === "analyze") {
    return;
  }

  state.mode = mode;
  clearDownload();

  document.querySelectorAll("[data-mode]").forEach((button) => {
    button.classList.toggle(
      "active",
      button.dataset.mode === mode
    );
  });

  const messageField = $("message-field");
  const coverField = $("cover-field");
  const payloadField = $("payload-field");

  if (messageField) {
    messageField.classList.toggle(
      "hidden",
      mode !== "encode" || state.module === "forensics"
    );
  }

  if (coverField) {
    coverField.classList.toggle(
      "hidden",
      mode === "analyze"
    );
  }

  if (payloadField) {
    payloadField.classList.toggle(
      "hidden",
      mode !== "encode" || state.module !== "image"
    );
  }

  const action = $("action-btn");

  if (action) {
    action.textContent =
      mode === "encode" ? "Hide Data" :
      mode === "decode" ? "Extract Data" :
      "Analyze File";
  }
}

/* =========================================
   INPUT HELPERS
========================================= */

function getMessage() {
  const input = $("text-input") || $("message-input");

  return input ? input.value.trim() : "";
}

function getPayloadFile() {
  const input = $("payload-input");

  return input && input.files
    ? input.files[0] || null
    : null;
}

/* =========================================
   API RESPONSE HANDLING
========================================= */

async function parseResponse(response) {
  const contentType = response.headers.get("content-type") || "";

  if (contentType.includes("application/json")) {
    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.error || "Server request failed.");
    }

    return data;
  }

  if (!response.ok) {
    const message = await response.text();
    throw new Error(message || `Server error: ${response.status}`);
  }

  return await response.blob();
}

/* =========================================
   FILE EXTENSIONS
========================================= */

function getOutputExtension() {
  return {
    image: "png",
    audio: "wav",
    video: "avi",
    document: "pdf",
    text: "txt",
    network: "pcap"
  }[state.module] || "bin";
}

/* =========================================
   HIDE DATA
========================================= */

async function runEncode() {
  if (!state.file) {
    throw new Error("Please select a carrier file first.");
  }

  const form = new FormData();

  form.append("file", state.file);
  form.append("kind", state.module);

  if (state.module === "image") {
    const payload = getPayloadFile();

    if (payload) {
      form.append("payload", payload);
    } else {
      const message = getMessage();

      if (!message) {
        throw new Error("Enter a message or choose a payload file.");
      }

      form.append("message", message);
    }
  } else {
    const message = getMessage();

    if (!message) {
      throw new Error("Enter a message before hiding data.");
    }

    form.append("message", message);
  }

  const response = await fetch(`${API_BASE}/api/hide`, {
    method: "POST",
    body: form
  });

  const result = await parseResponse(response);

  if (!(result instanceof Blob)) {
    throw new Error("Unexpected server response.");
  }

  setDownload(
    result,
    `stegx_encoded.${getOutputExtension()}`
  );

  showResult(
    "Data hidden successfully",
    "Your encoded file is ready. Download it and keep the original carrier file."
  );
}

/* =========================================
   EXTRACT DATA
========================================= */

async function runDecode() {
  if (!state.file) {
    throw new Error("Please select an encoded carrier file.");
  }

  const form = new FormData();

  form.append("file", state.file);
  form.append("kind", state.module);

  const response = await fetch(`${API_BASE}/api/extract`, {
    method: "POST",
    body: form
  });

  const result = await parseResponse(response);

  if (result instanceof Blob) {
    setDownload(result, "stegx_recovered.bin");

    showResult(
      "Extraction completed",
      "The recovered file is ready to download."
    );

    return;
  }

  if (result.extracted_message !== undefined) {
    showResult(
      "Extracted message",
      String(result.extracted_message)
    );

    return;
  }

  throw new Error("No recoverable data was returned.");
}

/* =========================================
   FORENSIC ANALYSIS
========================================= */

async function runAnalysis() {
  if (!state.file) {
    throw new Error("Please select a file to analyze.");
  }

  const form = new FormData();

  form.append("file", state.file);

  const response = await fetch(`${API_BASE}/api/analyze`, {
    method: "POST",
    body: form
  });

  const data = await parseResponse(response);

  const report = data.report || data;

  const output = Object.entries(report)
    .map(([key, value]) => {
      const formatted =
        typeof value === "object" && value !== null
          ? JSON.stringify(value, null, 2)
          : String(value);

      return `${key}: ${formatted}`;
    })
    .join("\n\n");

  showResult(
    "Forensic analysis completed",
    output
  );
}

/* =========================================
   MAIN PROCESSING ENGINE
========================================= */

async function runOperation() {
  const button = $("action-btn");

  if (button) {
    button.disabled = true;
    button.classList.add("is-processing");
    button.textContent = "SCANNING...";
  }

  clearDownload();

  if ($("result")) {
    $("result").classList.add("hidden");
  }

  SoundFX.scanning();

  try {
    if (state.mode === "encode") {
      await runEncode();
    } else if (state.mode === "decode") {
      await runDecode();
    } else {
      await runAnalysis();
    }
  } catch (error) {
    console.error("STEG-X operation error:", error);

    let message = error.message || "Something went wrong.";

    if (
      error instanceof TypeError ||
      message.toLowerCase().includes("failed to fetch")
    ) {
      message =
        "Cannot connect to STEG-X backend. Check Render deployment and CORS settings.";
    }

    showError(message);
  } finally {
    if (button) {
      button.disabled = false;
      button.classList.remove("is-processing");

      button.textContent =
        state.mode === "encode" ? "Hide Data" :
        state.mode === "decode" ? "Extract Data" :
        "Analyze File";
    }
  }
}

/* =========================================
   CLEAR WORKSPACE
========================================= */

function clearWorkspace() {
  state.file = null;
  state.payload = null;

  if ($("file-input")) {
    $("file-input").value = "";
  }

  if ($("payload-input")) {
    $("payload-input").value = "";
  }

  if ($("file-name")) {
    $("file-name").textContent = "No file selected";
  }

  if ($("text-input")) {
    $("text-input").value = "";
  }

  if ($("message-input")) {
    $("message-input").value = "";
  }

  clearDownload();

  if ($("result")) {
    $("result").classList.add("hidden");
  }

  SoundFX.click();
}

/* =========================================
   EVENT LISTENERS
========================================= */

document.querySelectorAll("[data-module]").forEach((button) => {
  button.addEventListener("click", () => {
    selectModule(button.dataset.module);
  });
});

document.querySelectorAll("[data-mode]").forEach((button) => {
  button.addEventListener("click", () => {
    updateMode(button.dataset.mode);
    SoundFX.click();
  });
});

if ($("file-input")) {
  $("file-input").addEventListener("change", (event) => {
    state.file = event.target.files[0] || null;

    if ($("file-name")) {
      $("file-name").textContent =
        state.file
          ? `${state.file.name} (${(state.file.size / 1024).toFixed(1)} KB)`
          : "No file selected";
    }

    if (state.file) {
      SoundFX.upload();
    }
  });
}

if ($("payload-input")) {
  $("payload-input").addEventListener("change", (event) => {
    state.payload = event.target.files[0] || null;

    if (state.payload) {
      SoundFX.upload();
    }
  });
}

if ($("action-btn")) {
  $("action-btn").addEventListener("click", runOperation);
}

if ($("run-btn")) {
  $("run-btn").addEventListener("click", runOperation);
}

if ($("clear-btn")) {
  $("clear-btn").addEventListener("click", clearWorkspace);
}

/* =========================================
   START APPLICATION
========================================= */

createSoundControl();
selectModule("image");
