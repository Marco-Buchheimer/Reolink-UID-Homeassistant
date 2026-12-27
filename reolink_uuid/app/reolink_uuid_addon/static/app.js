const FEATURE_LABELS = {
  stream: "Live-Stream",
  snapshot: "Snapshot",
  motion: "Bewegung",
  person: "Person",
  vehicle: "Fahrzeug",
  animal: "Tier",
  doorbell: "Klingel",
  wifi: "WLAN-Signal",
};

const state = {
  cameras: [],
  currentUid: null,
  scanTimer: null,
  mediaStream: null,
  detector: null,
};

const els = {
  views: {
    dashboard: document.getElementById("view-dashboard"),
    add: document.getElementById("view-add"),
    config: document.getElementById("view-config"),
  },
  grid: document.getElementById("camera-grid"),
  empty: document.getElementById("empty-state"),
  scanResult: document.getElementById("scan-result"),
  uidInput: document.getElementById("uid-input"),
  uidFeedback: document.getElementById("uid-feedback"),
  addFeedback: document.getElementById("add-feedback"),
  scanFeedback: document.getElementById("scan-feedback"),
  uploadFeedback: document.getElementById("upload-feedback"),
  configFeedback: document.getElementById("config-feedback"),
};

function showView(name) {
  Object.entries(els.views).forEach(([key, node]) => {
    node.classList.toggle("active", key === name);
  });
  document.querySelectorAll(".tab").forEach((tab) => {
    tab.classList.toggle("active", tab.dataset.view === name);
  });
  if (name !== "add") {
    stopScanner();
  }
}

function setFeedback(node, message, ok = false) {
  node.textContent = message || "";
  node.classList.toggle("ok", Boolean(ok && message));
  node.classList.toggle("error", Boolean(message && !ok));
}

async function api(path, options = {}) {
  const response = await fetch(path, options);
  const contentType = response.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    const payload = await response.json();
    if (!response.ok || payload.ok === false) {
      throw new Error(payload.error || payload.detail || "Anfrage fehlgeschlagen.");
    }
    return payload;
  }
  if (!response.ok) {
    throw new Error("Anfrage fehlgeschlagen.");
  }
  return response;
}

function capabilityList(camera) {
  const caps = camera.capabilities || {};
  const features = camera.features || {};
  return Object.keys(FEATURE_LABELS)
    .filter((key) => caps[key] && features[key] !== false)
    .map((key) => FEATURE_LABELS[key]);
}

function renderCameras() {
  els.grid.innerHTML = "";
  els.empty.classList.toggle("hidden", state.cameras.length > 0);
  state.cameras.forEach((camera) => {
    const card = document.createElement("article");
    card.className = "camera-card";
    const online = Boolean(camera.online);
    const features = capabilityList(camera)
      .map((label) => `<span>${label}</span>`)
      .join("");
    card.innerHTML = `
      ${
        online && camera.features?.snapshot !== false
          ? `<img alt="Snapshot ${camera.name}" src="api/cameras/${camera.uid}/snapshot?ts=${Date.now()}" />`
          : `<div class="placeholder">${online ? "Kein Snapshot" : "Offline"}</div>`
      }
      <div class="card-body">
        <div class="card-head">
          <strong>${camera.name}</strong>
          <span class="status ${online ? "online" : "offline"}">${online ? "Online" : "Offline"}</span>
        </div>
        <div class="meta">
          <div>UID: ${camera.uid}</div>
          <div>Modell: ${camera.model || "unbekannt"}</div>
          <div>Verbindung: ${camera.connection === "p2p" ? "UID-Fernzugriff" : camera.host || "unbekannt"}</div>
          ${camera.last_error ? `<div>${camera.last_error}</div>` : ""}
        </div>
        <div class="features">${features || "<span>Keine Funktionen erkannt</span>"}</div>
        <div class="toolbar-actions" style="margin-top:14px">
          <button class="btn secondary" data-config="${camera.uid}">Konfigurieren</button>
        </div>
      </div>
    `;
    els.grid.appendChild(card);
  });
}

async function loadCameras() {
  const payload = await api("api/cameras");
  state.cameras = payload.cameras || [];
  renderCameras();
}

async function validateUid(value) {
  if (!value.trim()) {
    setFeedback(els.uidFeedback, "");
    return null;
  }
  try {
    const payload = await api("api/uid/validate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ uid: value }),
    });
    els.uidInput.value = payload.uid;
    setFeedback(els.uidFeedback, `UID erkannt: ${payload.uid}`, true);
    return payload.uid;
  } catch (err) {
    setFeedback(els.uidFeedback, err.message, false);
    return null;
  }
}

async function decodeQrFile(file) {
  const data = new FormData();
  data.append("file", file);
  const payload = await api("api/qr/decode", { method: "POST", body: data });
  els.uidInput.value = payload.uid;
  setFeedback(els.uidFeedback, `UID aus QR-Code: ${payload.uid}`, true);
  return payload.uid;
}

async function startScanner() {
  stopScanner();
  if (!navigator.mediaDevices?.getUserMedia) {
    setFeedback(els.scanFeedback, "Dieser Browser erlaubt keinen Kamerazugriff. Bitte ein QR-Bild hochladen.", false);
    return;
  }
  try {
    state.mediaStream = await navigator.mediaDevices.getUserMedia({
      video: { facingMode: { ideal: "environment" } },
      audio: false,
    });
  } catch (err) {
    setFeedback(els.scanFeedback, "Kamerazugriff wurde verweigert oder ist nicht verfügbar.", false);
    return;
  }
  const video = document.getElementById("scanner-video");
  video.srcObject = state.mediaStream;
  await video.play();
  if ("BarcodeDetector" in window) {
    state.detector = new BarcodeDetector({ formats: ["qr_code"] });
  }
  setFeedback(els.scanFeedback, "Scanner aktiv. QR-Code der Kamera in das Bild halten.", true);
  state.scanTimer = window.setInterval(scanFrame, 700);
}

function stopScanner() {
  if (state.scanTimer) {
    window.clearInterval(state.scanTimer);
    state.scanTimer = null;
  }
  if (state.mediaStream) {
    state.mediaStream.getTracks().forEach((track) => track.stop());
    state.mediaStream = null;
  }
}

async function scanFrame() {
  const video = document.getElementById("scanner-video");
  if (!video.videoWidth) {
    return;
  }
  try {
    if (state.detector) {
      const codes = await state.detector.detect(video);
      if (codes.length) {
        const uid = await validateUid(codes[0].rawValue);
        if (uid) {
          setFeedback(els.scanFeedback, `QR-Code erkannt: ${uid}`, true);
          stopScanner();
        }
        return;
      }
    }
    const canvas = document.getElementById("scanner-canvas");
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    const context = canvas.getContext("2d");
    context.drawImage(video, 0, 0);
    const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.85));
    if (!blob) {
      return;
    }
    const file = new File([blob], "scan.jpg", { type: "image/jpeg" });
    const uid = await decodeQrFile(file);
    if (uid) {
      setFeedback(els.scanFeedback, `QR-Code erkannt: ${uid}`, true);
      stopScanner();
    }
  } catch (_err) {
    // Keep scanning until a valid code is found.
  }
}

function fillConfig(camera) {
  state.currentUid = camera.uid;
  document.getElementById("config-uid").value = camera.uid;
  document.getElementById("config-title").textContent = camera.name;
  document.getElementById("config-meta").textContent = `UID ${camera.uid} · Modell ${camera.model || "unbekannt"} · ${camera.online ? "Online" : "Offline"}`;
  document.getElementById("config-name").value = camera.name || "";
  document.getElementById("config-host").value = camera.host || "";
  document.getElementById("config-username").value = camera.username || "admin";
  document.getElementById("config-password").value = "";
  const box = document.getElementById("feature-toggles");
  box.innerHTML = "";
  Object.entries(FEATURE_LABELS).forEach(([key, label]) => {
    const supported = camera.capabilities?.[key];
    const enabled = camera.features?.[key] !== false;
    const wrapper = document.createElement("label");
    wrapper.innerHTML = `<input type="checkbox" data-feature="${key}" ${enabled ? "checked" : ""} ${supported === false ? "disabled" : ""} /> ${label}${supported === false ? " (nicht verfügbar)" : ""}`;
    box.appendChild(wrapper);
  });
  document.getElementById("diagnose-box").classList.add("hidden");
  setFeedback(els.configFeedback, "");
  showView("config");
}

async function openConfig(uid) {
  const payload = await api(`api/cameras/${uid}`);
  fillConfig(payload.camera);
}

document.querySelectorAll(".tab").forEach((tab) => {
  tab.addEventListener("click", () => showView(tab.dataset.view));
});

document.querySelectorAll(".chip").forEach((chip) => {
  chip.addEventListener("click", () => {
    document.querySelectorAll(".chip").forEach((item) => item.classList.toggle("active", item === chip));
    document.querySelectorAll(".mode").forEach((mode) => mode.classList.add("hidden"));
    document.getElementById(`mode-${chip.dataset.mode}`).classList.remove("hidden");
    if (chip.dataset.mode !== "scan") {
      stopScanner();
    }
  });
});

document.getElementById("btn-refresh").addEventListener("click", () => {
  loadCameras().catch((err) => setFeedback(els.addFeedback, err.message, false));
});

document.getElementById("btn-scan").addEventListener("click", async () => {
  els.scanResult.classList.remove("hidden");
  els.scanResult.textContent = "LAN-Suche läuft …";
  try {
    const payload = await api("api/discover", { method: "POST" });
    const devices = payload.devices || [];
    if (!devices.length) {
      els.scanResult.textContent = "Keine Reolink-Geräte im lokalen Netz gefunden.";
      return;
    }
    els.scanResult.innerHTML = `<strong>${devices.length} Gerät(e) gefunden</strong><ul>${devices
      .map((device) => `<li>${device.host} · UID ${device.uid || "unbekannt"}${device.already_added ? " · bereits hinzugefügt" : ""}</li>`)
      .join("")}</ul>`;
  } catch (err) {
    els.scanResult.textContent = err.message;
  }
});

els.grid.addEventListener("click", (event) => {
  const button = event.target.closest("[data-config]");
  if (button) {
    openConfig(button.dataset.config).catch((err) => alert(err.message));
  }
});

els.uidInput.addEventListener("blur", () => validateUid(els.uidInput.value));
document.getElementById("qr-file").addEventListener("change", async (event) => {
  const file = event.target.files?.[0];
  if (!file) {
    return;
  }
  try {
    await decodeQrFile(file);
    setFeedback(els.uploadFeedback, "QR-Code erfolgreich gelesen.", true);
  } catch (err) {
    setFeedback(els.uploadFeedback, err.message, false);
  }
});

document.getElementById("btn-start-scan").addEventListener("click", startScanner);
document.getElementById("btn-stop-scan").addEventListener("click", () => {
  stopScanner();
  setFeedback(els.scanFeedback, "Scanner gestoppt.", true);
});

document.getElementById("add-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const uid = await validateUid(els.uidInput.value);
  if (!uid) {
    setFeedback(els.addFeedback, "Bitte eine gültige UID eingeben oder einen QR-Code scannen.", false);
    return;
  }
  const password = document.getElementById("password-input").value;
  if (!password) {
    setFeedback(els.addFeedback, "Das Kamerapasswort ist erforderlich.", false);
    return;
  }
  setFeedback(els.addFeedback, "Kamera wird per UID gesucht und registriert …", true);
  try {
    await api("api/cameras", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        uid,
        password,
        username: document.getElementById("username-input").value || "admin",
        name: document.getElementById("name-input").value || null,
        host: document.getElementById("host-input").value || null,
      }),
    });
    document.getElementById("add-form").reset();
    document.getElementById("username-input").value = "admin";
    setFeedback(els.addFeedback, "Kamera wurde hinzugefügt.", true);
    await loadCameras();
    showView("dashboard");
  } catch (err) {
    setFeedback(els.addFeedback, err.message, false);
  }
});

document.getElementById("btn-back").addEventListener("click", () => showView("dashboard"));

document.getElementById("config-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const features = {};
  document.querySelectorAll("#feature-toggles input[data-feature]").forEach((input) => {
    features[input.dataset.feature] = input.checked;
  });
  const body = {
    name: document.getElementById("config-name").value,
    host: document.getElementById("config-host").value,
    username: document.getElementById("config-username").value,
    features,
  };
  const password = document.getElementById("config-password").value;
  if (password) {
    body.password = password;
  }
  try {
    const payload = await api(`api/cameras/${state.currentUid}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    fillConfig(payload.camera);
    setFeedback(els.configFeedback, "Einstellungen gespeichert.", true);
    await loadCameras();
  } catch (err) {
    setFeedback(els.configFeedback, err.message, false);
  }
});

document.getElementById("btn-test").addEventListener("click", async () => {
  setFeedback(els.configFeedback, "Verbindung wird getestet …", true);
  try {
    const payload = await api(`api/cameras/${state.currentUid}/test`, { method: "POST" });
    fillConfig(payload.camera);
    setFeedback(els.configFeedback, "Verbindung erfolgreich.", true);
  } catch (err) {
    setFeedback(els.configFeedback, err.message, false);
  }
});

document.getElementById("btn-diagnose").addEventListener("click", async () => {
  const box = document.getElementById("diagnose-box");
  box.classList.remove("hidden");
  box.textContent = "Diagnose läuft …";
  try {
    const payload = await api(`api/cameras/${state.currentUid}/diagnose`);
    const diag = payload.diagnostics;
    box.innerHTML = `
      <strong>${diag.ok ? "Diagnose erfolgreich" : "Diagnose mit Problemen"}</strong>
      <ul>${diag.steps.map((step) => `<li>${step.ok ? "OK" : "Fehler"}: ${step.detail}</li>`).join("")}</ul>
      ${diag.recommendations.length ? `<p>Empfehlungen:</p><ul>${diag.recommendations.map((item) => `<li>${item}</li>`).join("")}</ul>` : ""}
    `;
  } catch (err) {
    box.textContent = err.message;
  }
});

document.getElementById("btn-delete").addEventListener("click", async () => {
  if (!window.confirm("Diese Kamera wirklich entfernen?")) {
    return;
  }
  try {
    await api(`api/cameras/${state.currentUid}`, { method: "DELETE" });
    await loadCameras();
    showView("dashboard");
  } catch (err) {
    setFeedback(els.configFeedback, err.message, false);
  }
});

async function boot() {
  try {
    const payload = await api("api/bootstrap");
    document.getElementById("username-input").value = payload.default_username || "admin";
    state.cameras = payload.cameras || [];
    renderCameras();
    window.setInterval(() => {
      if (els.views.dashboard.classList.contains("active")) {
        loadCameras().catch(() => undefined);
      }
    }, Math.max(5000, (payload.poll_interval || 10) * 1000));
  } catch (err) {
    els.empty.classList.remove("hidden");
    els.empty.textContent = err.message;
  }
}

boot();
