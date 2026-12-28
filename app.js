
"use strict";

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
    accept: ".pcap,.pcapng,application/vnd.tcpdump.pcap",
    label: "PCAP carrier"
  },
  forensics: {
    title: "Forensic Lab",
    kicker: "DIGITAL FORENSICS",
    desc: "Analyze file hashes, entropy and file signatures.",
    accept: "*/*",
    label: "Evidence file"
  }
};

function showError(message) {
  showResult("Operation failed", message || "Something went wrong.", true);
}

function showResult(title, description, isError = false) {
  const result = $("result");
  if (!result) return;

  result.classList.remove("hidden");
  result.dataset.status = isError ? "error" : "success";

  if ($("result-title")) $("result-title").textContent = title;
  if ($("result-desc")) $("result-desc").textContent = description;
}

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

function selectModule(name) {
  if (!modules[name]) return;

  state.module = name;
  state.file = null;
  state.payload = null;

  clearDownload();

  const config = modules[name];

  if ($("module-title")) $("module-title").textContent = config.title;
  if ($("module-kicker")) $("module-kicker").textContent = config.kicker;
  if ($("module-desc")) $("module-desc").textContent = config.desc;

  const input = $("file-input");
  if (input) {
    input.value = "";
    input.accept = config.accept;
  }

  if ($("file-name")) $("file-name").textContent = "No file selected";
  if ($("file-label")) $("file-label").textContent = config.label;

  const payloadInput = $("payload-input");
  if (payloadInput) payloadInput.value = "";

  if ($("message-input")) $("message-input").value = "";
  if ($("text-input")) $("text-input").value = "";

  document.querySelectorAll("[data-module]").forEach((button) => {
    button.classList.toggle(
      "active",
      button.dataset.module === name
    );
  });

  const messageField = $("message-field");
  const coverField = $("cover-field");

  if (messageField) {
    messageField.classList.toggle(
      "hidden",
      name === "forensics" || state.mode === "decode"
    );
  }

  if (coverField) {
    coverField.classList.toggle(
      "hidden",
      name !== "image" || state.mode !== "encode"
    );
  }

  if (name === "forensics") updateMode("analyze");
  else updateMode("encode");

  if ($("notice")) {
    $("notice").textContent =
      name === "image"
        ? "JPEG and PNG support depends on the backend encoding method. Compression and resizing can damage hidden data."
        : "Some modules use experimental or legacy encoding methods. Always test with a copy of your original file.";
  }
}

function updateMode(mode) {
  if (!["encode", "decode", "analyze"].includes(mode)) return;

  if (state.module === "forensics") mode = "analyze";
  if (state.module !== "forensics" && mode === "analyze") return;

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

  if (messageField) {
    messageField.classList.toggle(
      "hidden",
      mode !== "encode" || state.module === "forensics"
    );
  }

  if (coverField) {
    coverField.classList.toggle(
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

function getMessage() {
  const input = $("text-input") || $("message-input");
  return input ? input.value.trim() : "";
}

function getPayloadFile() {
  const input = $("payload-input");
  return input && input.files ? input.files[0] || null : null;
}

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
    const text = await response.text();
    throw new Error(text || "Server request failed.");
  }

  return await response.blob();
}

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

  const response = await fetch("/api/hide", {
    method: "POST",
    body: form
  });

  const blob = await parseResponse(response);

  if (!(blob instanceof Blob)) {
    throw new Error("Unexpected server response.");
  }

  const extension = {
    image: "png",
    audio: "wav",
    video: "avi",
    document: "pdf",
    text: "txt",
    network: "pcap"
  }[state.module] || "bin";

  setDownload(blob, `stegx_encoded.${extension}`);

  showResult(
    "Data hidden successfully",
    "Your encoded file is ready. Download it and keep the original carrier file."
  );
}

async function runDecode() {
  if (!state.file) {
    throw new Error("Please select an encoded carrier file.");
  }

  const form = new FormData();
  form.append("file", state.file);
  form.append("kind", state.module);

  const response = await fetch("/api/extract", {
    method: "POST",
    body: form
  });

  const result = await parseResponse(response);

  if (result instanceof Blob) {
    const filename =
      state.module === "image"
        ? "stegx_recovered.bin"
        : "stegx_extracted.bin";

    setDownload(result, filename);

    showResult(
      "Extraction completed",
      "The recovered file is ready to download."
    );

    return;
  }

  if (result.message !== undefined) {
    showResult("Extracted message", String(result.message));
    return;
  }

  throw new Error("No recoverable data was returned.");
}

async function runAnalysis() {
  if (!state.file) {
    throw new Error("Please select a file to analyze.");
  }

  const form = new FormData();
  form.append("file", state.file);

  const response = await fetch("/api/analyze", {
    method: "POST",
    body: form
  });

  const data = await parseResponse(response);

  const output = Object.entries(data)
    .map(([key, value]) => `${key}: ${
      typeof value === "object"
        ? JSON.stringify(value)
        : value
    }`)
    .join("\n");

  showResult("Forensic analysis completed", output);
}

async function runOperation() {
  const button = $("action-btn");

  if (button) {
    button.disabled = true;
    button.textContent = "Processing...";
  }

  clearDownload();

  try {
    if (state.mode === "encode") {
      await runEncode();
    } else if (state.mode === "decode") {
      await runDecode();
    } else {
      await runAnalysis();
    }
  } catch (error) {
    showError(error.message);
  } finally {
    if (button) {
      button.disabled = false;
      button.textContent =
        state.mode === "encode" ? "Hide Data" :
        state.mode === "decode" ? "Extract Data" :
        "Analyze File";
    }
  }
}

function clearWorkspace() {
  state.file = null;
  state.payload = null;

  if ($("file-input")) $("file-input").value = "";
  if ($("payload-input")) $("payload-input").value = "";
  if ($("file-name")) $("file-name").textContent = "No file selected";
  if ($("text-input")) $("text-input").value = "";
  if ($("message-input")) $("message-input").value = "";

  clearDownload();

  if ($("result")) $("result").classList.add("hidden");
}

document.querySelectorAll("[data-module]").forEach((button) => {
  button.addEventListener("click", () => {
    selectModule(button.dataset.module);
  });
});

document.querySelectorAll("[data-mode]").forEach((button) => {
  button.addEventListener("click", () => {
    updateMode(button.dataset.mode);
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
  });
}

if ($("payload-input")) {
  $("payload-input").addEventListener("change", (event) => {
    state.payload = event.target.files[0] || null;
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

selectModule("image");
