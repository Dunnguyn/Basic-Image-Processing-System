const state = {
  imageId: null,
  previewUrl: "",
  dominantColors: [],
  processedImageUrl: "",
  selectedFileName: "",
  localSelectionUrl: "",
  activeTab: "recolor",
  isLoading: false,
  progressValue: 0,
  progressTimer: null,
};

const previewDefaults = {
  before: "/static/img/beforeImage.png",
  after: "/static/img/afterImage.png",
};

const paletteRoleNames = [
  "Primary",
  "Secondary",
  "Tertiary",
  "Neutral",
  "Accent 05",
  "Accent 06",
  "Accent 07",
  "Accent 08",
  "Accent 09",
  "Accent 10",
];

const elements = {
  imageInput: document.getElementById("imageInput"),
  clusterRange: document.getElementById("clusterRange"),
  clusterInput: document.getElementById("clusterInput"),
  clusterDisplay: document.getElementById("clusterDisplay"),
  sharpenRange: document.getElementById("sharpenRange"),
  sharpenInput: document.getElementById("sharpenInput"),
  sharpenDisplay: document.getElementById("sharpenDisplay"),
  sharpenSource: document.getElementById("sharpenSource"),
  backgroundSource: document.getElementById("backgroundSource"),
  backgroundMethod: document.getElementById("backgroundMethod"),
  backgroundMode: document.getElementById("backgroundMode"),
  backgroundColor: document.getElementById("backgroundColor"),
  backgroundColorControls: document.getElementById("backgroundColorControls"),
  backgroundBlurControls: document.getElementById("backgroundBlurControls"),
  backgroundBlurRange: document.getElementById("backgroundBlurRange"),
  backgroundBlurInput: document.getElementById("backgroundBlurInput"),
  backgroundBlurDisplay: document.getElementById("backgroundBlurDisplay"),
  uploadButton: document.getElementById("uploadButton"),
  analyzeButton: document.getElementById("analyzeButton"),
  recolorButton: document.getElementById("recolorButton"),
  sharpenButton: document.getElementById("sharpenButton"),
  removeBackgroundButton: document.getElementById("removeBackgroundButton"),
  downloadButton: document.getElementById("downloadButton"),
  paletteContainer: document.getElementById("paletteContainer"),
  paletteCount: document.getElementById("paletteCount"),
  palettePanel: document.getElementById("palettePanel"),
  beforeImage: document.getElementById("beforeImage"),
  afterImage: document.getElementById("afterImage"),
  statusMessage: document.getElementById("statusMessage"),
  loadingIndicator: document.getElementById("loadingIndicator"),
  analysisSummary: document.getElementById("analysisSummary"),
  progressShell: document.getElementById("progressShell"),
  progressLabel: document.getElementById("progressLabel"),
  progressValue: document.getElementById("progressValue"),
  progressBar: document.getElementById("progressBar"),
  tabButtons: Array.from(document.querySelectorAll("[data-tab]")),
  tabPanels: Array.from(document.querySelectorAll("[data-tab-panel]")),
};

function setStatus(message, isError = false) {
  elements.statusMessage.textContent = message;
  elements.statusMessage.dataset.error = isError ? "true" : "false";
  elements.statusMessage.style.color = isError ? "#8E2C20" : "";
}

function updateProgress(value) {
  const normalized = Math.max(0, Math.min(100, Math.round(value)));
  state.progressValue = normalized;
  elements.progressBar.style.width = `${normalized}%`;
  elements.progressValue.textContent = `${normalized}%`;
}

function clearProgressTimer() {
  if (state.progressTimer) {
    window.clearInterval(state.progressTimer);
    state.progressTimer = null;
  }
}

function showProgress(label, initialValue = 0) {
  elements.progressLabel.textContent = label;
  elements.progressShell.classList.remove("hidden");
  updateProgress(initialValue);
}

function hideProgress() {
  clearProgressTimer();
  elements.progressShell.classList.add("hidden");
  updateProgress(0);
}

function startSimulatedProgress(label, initialValue = 8, ceiling = 92) {
  clearProgressTimer();
  showProgress(label, initialValue);
  state.progressTimer = window.setInterval(() => {
    if (state.progressValue >= ceiling) {
      return;
    }

    const remaining = ceiling - state.progressValue;
    const increment = remaining > 30 ? 7 : remaining > 15 ? 4 : 2;
    updateProgress(state.progressValue + increment);
  }, 260);
}

function setLoading(isLoading, message) {
  state.isLoading = isLoading;
  elements.loadingIndicator.classList.toggle("hidden", !isLoading);
  if (message) {
    setStatus(message, false);
  }
  refreshActionAvailability();
}

async function finishProgress(success) {
  clearProgressTimer();
  if (success) {
    updateProgress(100);
    await new Promise((resolve) => window.setTimeout(resolve, 220));
  }
  hideProgress();
}

async function runWithSimulatedProgress(label, message, task) {
  setLoading(true, message);
  startSimulatedProgress(label);

  try {
    const result = await task();
    await finishProgress(true);
    return result;
  } catch (error) {
    await finishProgress(false);
    throw error;
  } finally {
    setLoading(false);
  }
}

function requestJson(url, options = {}) {
  return fetch(url, options).then(async (response) => {
    const contentType = response.headers.get("content-type") || "";
    const payload = contentType.includes("application/json") ? await response.json() : null;

    if (!response.ok) {
      const message = payload?.detail || "Request failed.";
      throw new Error(message);
    }

    return payload;
  });
}

function uploadWithProgress(formData) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", "/api/images/upload");
    xhr.responseType = "json";

    xhr.upload.addEventListener("progress", (event) => {
      if (!event.lengthComputable) {
        return;
      }
      const percent = Math.round((event.loaded / event.total) * 100);
      updateProgress(percent);
    });

    xhr.addEventListener("load", () => {
      const payload = xhr.response;
      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(payload);
        return;
      }

      const message = payload?.detail || "Upload failed.";
      reject(new Error(message));
    });

    xhr.addEventListener("error", () => {
      reject(new Error("Upload failed."));
    });

    xhr.send(formData);
  });
}

function setActiveTab(tabName) {
  state.activeTab = tabName;

  elements.tabButtons.forEach((button) => {
    const isActive = button.dataset.tab === tabName;
    button.classList.toggle("is-active", isActive);
    button.setAttribute("aria-selected", String(isActive));
    button.disabled = state.isLoading;
  });

  elements.tabPanels.forEach((panel) => {
    panel.hidden = panel.dataset.tabPanel !== tabName;
  });

  elements.palettePanel.hidden = tabName !== "recolor";
}

function clampValue(value, min, max, fallback) {
  const numericValue = Number(value);
  if (Number.isNaN(numericValue)) {
    return fallback;
  }
  return Math.min(max, Math.max(min, numericValue));
}

function syncClusterInputs(source, target) {
  const clamped = clampValue(source.value, 2, 10, 5);
  const normalized = String(Math.round(clamped));
  source.value = normalized;
  target.value = normalized;
  elements.clusterDisplay.textContent = `${normalized} nodes`;
}

function syncSharpenInputs(source, target) {
  const clamped = clampValue(source.value, 0.1, 5, 1.2);
  const normalized = clamped.toFixed(1);
  source.value = normalized;
  target.value = normalized;
  elements.sharpenDisplay.textContent = `${normalized}x`;
}

function syncBackgroundBlurInputs(source, target) {
  let normalized = Math.round(clampValue(source.value, 1, 51, 9));
  if (normalized % 2 === 0) {
    normalized += 1;
  }
  normalized = Math.min(51, normalized);
  const value = String(normalized);
  source.value = value;
  target.value = value;
  elements.backgroundBlurDisplay.textContent = value;
}

function toggleBackgroundModeControls() {
  const mode = elements.backgroundMode.value;
  const showColor = mode === "solid";
  const showBlur = mode === "blur";

  elements.backgroundColorControls.hidden = !showColor;
  elements.backgroundBlurControls.hidden = !showBlur;
  elements.backgroundColorControls.classList.toggle("hidden", !showColor);
  elements.backgroundBlurControls.classList.toggle("hidden", !showBlur);
}

function refreshActionAvailability() {
  const hasUploadedImage = Boolean(state.imageId);
  const hasPalette = state.dominantColors.length > 0;
  const isBusy = state.isLoading;

  elements.uploadButton.disabled = isBusy;
  elements.imageInput.disabled = isBusy;
  elements.analyzeButton.disabled = isBusy || !hasUploadedImage;
  elements.recolorButton.disabled = isBusy || !hasUploadedImage || !hasPalette;
  elements.sharpenButton.disabled = isBusy || !hasUploadedImage;
  elements.removeBackgroundButton.disabled = isBusy || !hasUploadedImage;
  elements.downloadButton.classList.toggle("disabled-link", !state.processedImageUrl || isBusy);

  setActiveTab(state.activeTab);
}

function hexToRgb(hexColor) {
  const value = hexColor.replace("#", "");
  return {
    r: parseInt(value.slice(0, 2), 16),
    g: parseInt(value.slice(2, 4), 16),
    b: parseInt(value.slice(4, 6), 16),
  };
}

function rgbToHex({ r, g, b }) {
  return `#${[r, g, b]
    .map((channel) => Math.max(0, Math.min(255, Math.round(channel))).toString(16).padStart(2, "0"))
    .join("")
    .toUpperCase()}`;
}

function mixColor(hexA, hexB, weight) {
  const a = hexToRgb(hexA);
  const b = hexToRgb(hexB);
  return rgbToHex({
    r: a.r + (b.r - a.r) * weight,
    g: a.g + (b.g - a.g) * weight,
    b: a.b + (b.b - a.b) * weight,
  });
}

function getContrastInk(hexColor) {
  const { r, g, b } = hexToRgb(hexColor);
  const luminance = (0.299 * r + 0.587 * g + 0.114 * b) / 255;
  return luminance > 0.66 ? "#071B15" : "#F7F7F2";
}

function buildToneScale(hexColor) {
  const tones = ["#000000"];
  for (let index = 1; index <= 5; index += 1) {
    tones.push(mixColor("#07150D", hexColor, index / 5));
  }
  for (let index = 1; index <= 6; index += 1) {
    tones.push(mixColor(hexColor, "#F7F7F3", index / 6));
  }
  return tones.slice(0, 12);
}

function buildToneStripMarkup(hexColor) {
  return buildToneScale(hexColor)
    .map((tone) => `<span class="palette-tone" style="background:${tone}"></span>`)
    .join("");
}

function getPaletteRole(index) {
  return paletteRoleNames[index] || `Cluster ${String(index + 1).padStart(2, "0")}`;
}

function updatePaletteCardVisual(card, targetHex) {
  const normalizedHex = targetHex.toUpperCase();
  const inkColor = getContrastInk(normalizedHex);
  card.style.setProperty("--card-color", normalizedHex);
  card.style.setProperty("--card-ink", inkColor);

  const hexElements = card.querySelectorAll("[data-target-hex]");
  hexElements.forEach((element) => {
    element.textContent = normalizedHex;
  });

  const toneStrip = card.querySelector(".palette-tones");
  if (toneStrip) {
    toneStrip.innerHTML = buildToneStripMarkup(normalizedHex);
  }
}

function renderPalette(colors) {
  state.dominantColors = colors;
  elements.paletteCount.textContent = `${colors.length} swatches`;

  if (!colors.length) {
    elements.paletteContainer.className = "palette-board empty-state";
    elements.paletteContainer.innerHTML = "<div class=\"palette-empty\">Upload an image and run analysis to generate the editable palette board.</div>";
    refreshActionAvailability();
    return;
  }

  elements.paletteContainer.className = "palette-board";
  elements.paletteContainer.innerHTML = colors
    .map((color, index) => {
      const roleName = getPaletteRole(index);
      const sourceHex = color.hex.toUpperCase();
      const inkColor = getContrastInk(sourceHex);

      return `
      <article class="palette-card" data-source="${sourceHex}" style="--card-color:${sourceHex}; --card-ink:${inkColor};">
        <div class="palette-card-main">
          <div class="palette-card-top">
            <div>
              <p class="palette-card-tag">Cluster ${String(index + 1).padStart(2, "0")}</p>
              <h3>${roleName}</h3>
            </div>
            <div class="palette-card-hex" data-target-hex>${sourceHex}</div>
          </div>

          <div class="palette-card-sub">
            <span>RGB (${color.rgb.r}, ${color.rgb.g}, ${color.rgb.b})</span>
            <span>${color.percentage}% coverage</span>
          </div>
        </div>

        <div class="palette-tones">${buildToneStripMarkup(sourceHex)}</div>

        <div class="palette-card-footer">
          <span class="palette-input-label">Target Tone</span>
          <div class="palette-picker-wrap">
            <input
              type="color"
              class="palette-picker"
              value="${sourceHex}"
              aria-label="Replacement color ${index + 1}"
              data-target-color
            >
            <span class="palette-picker-value" data-target-hex>${sourceHex}</span>
          </div>
        </div>
      </article>
    `;
    })
    .join("");

  refreshActionAvailability();
}

function buildColorMapping() {
  const cards = elements.paletteContainer.querySelectorAll(".palette-card");
  const mapping = {};

  cards.forEach((card) => {
    const source = card.dataset.source;
    const target = card.querySelector("[data-target-color]").value.toUpperCase();
    mapping[source] = target;
  });

  return mapping;
}

function resetDownloadLink() {
  elements.downloadButton.href = "#";
  elements.downloadButton.classList.add("disabled-link");
}

function resetProcessedState() {
  state.processedImageUrl = "";
  elements.afterImage.src = previewDefaults.after;
  resetDownloadLink();
}

function updateProcessedPreview(processedUrl) {
  state.processedImageUrl = processedUrl;
  elements.afterImage.src = `${processedUrl}?t=${Date.now()}`;
  elements.downloadButton.href = processedUrl;
  elements.downloadButton.classList.remove("disabled-link");
}

function releaseLocalSelectionUrl() {
  if (state.localSelectionUrl) {
    URL.revokeObjectURL(state.localSelectionUrl);
    state.localSelectionUrl = "";
  }
}

function resetWorkflowState() {
  state.imageId = null;
  state.previewUrl = "";
  state.selectedFileName = "";
  renderPalette([]);
  resetProcessedState();
  refreshActionAvailability();
}

async function uploadImage() {
  const file = elements.imageInput.files?.[0];
  if (!file) {
    setStatus("Select an image before uploading.", true);
    return;
  }

  const formData = new FormData();
  formData.append("file", file);

  setLoading(true, "Uploading image...");
  showProgress("Upload Progress", 0);

  try {
    const payload = await uploadWithProgress(formData);
    await finishProgress(true);

    state.imageId = payload.image_id;
    state.previewUrl = `${payload.preview_url}?t=${Date.now()}`;
    state.selectedFileName = payload.original_filename;
    elements.beforeImage.src = state.previewUrl;
    renderPalette([]);
    resetProcessedState();
    elements.sharpenSource.value = "original";
    elements.backgroundSource.value = "original";
    elements.backgroundMethod.value = "rembg";
    elements.backgroundMode.value = "transparent";
    elements.backgroundColor.value = "#FFFFFF";
    syncBackgroundBlurInputs(elements.backgroundBlurInput, elements.backgroundBlurRange);
    toggleBackgroundModeControls();
    refreshActionAvailability();

    elements.analysisSummary.textContent = `Uploaded ${payload.original_filename}. Switch tabs to recolor, sharpen, or remove the background.`;
    setStatus(`Uploaded ${payload.original_filename}.`);
  } catch (error) {
    await finishProgress(false);
    setStatus(error.message, true);
  } finally {
    setLoading(false);
  }
}

async function analyzeImage() {
  if (!state.imageId) {
    setStatus("Upload an image before analysis.", true);
    return;
  }

  const k = Number(elements.clusterInput.value);

  try {
    const payload = await runWithSimulatedProgress("Analysis Progress", "Analyzing dominant colors...", () => requestJson("/api/images/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        image_id: state.imageId,
        k,
      }),
    }));

    renderPalette(payload.dominant_colors);
    setActiveTab("recolor");

    const summary = payload.dominant_colors.map((color) => `${color.hex} (${color.percentage}%)`).join(", ");
    elements.analysisSummary.textContent = `Detected ${payload.k} dominant clusters. Palette: ${summary}.`;
    setStatus(`Analysis complete with ${payload.k} clusters.`);
  } catch (error) {
    setStatus(error.message, true);
  }
}

async function recolorImage() {
  if (!state.imageId || !state.dominantColors.length) {
    setStatus("Analyze colors before recoloring.", true);
    return;
  }

  try {
    const payload = await runWithSimulatedProgress("Recolor Progress", "Applying recolor...", () => requestJson("/api/images/recolor", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        image_id: state.imageId,
        color_mapping: buildColorMapping(),
      }),
    }));

    updateProcessedPreview(payload.processed_image_url);
    setActiveTab("recolor");
    elements.analysisSummary.textContent = `Recolor applied with ${Object.keys(payload.applied_mapping).length} mapped palette entries.`;
    setStatus("Recolor complete.");
  } catch (error) {
    setStatus(error.message, true);
  }
}

async function sharpenImage() {
  if (!state.imageId) {
    setStatus("Upload an image before sharpening.", true);
    return;
  }

  const sourceVersion = elements.sharpenSource.value;
  const intensity = Number(elements.sharpenInput.value);

  if (sourceVersion === "processed" && !state.processedImageUrl) {
    setStatus("No processed image is available yet. Recolor, sharpen, or remove the background first.", true);
    return;
  }

  try {
    const payload = await runWithSimulatedProgress("Sharpen Progress", "Applying sharpen filter...", () => requestJson("/api/images/sharpen", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        image_id: state.imageId,
        source_version: sourceVersion,
        intensity,
      }),
    }));

    updateProcessedPreview(payload.processed_image_url);
    setActiveTab("sharpen");
    elements.analysisSummary.textContent = `Sharpen applied to the ${payload.source_version} image with intensity ${payload.intensity.toFixed(1)}x.`;
    setStatus("Sharpen complete.");
  } catch (error) {
    setStatus(error.message, true);
  }
}

async function removeBackground() {
  if (!state.imageId) {
    setStatus("Upload an image before removing the background.", true);
    return;
  }

  const sourceVersion = elements.backgroundSource.value;
  const backgroundMode = elements.backgroundMode.value;
  const blurStrength = Number(elements.backgroundBlurInput.value);

  if (sourceVersion === "processed" && !state.processedImageUrl) {
    setStatus("No processed image is available yet. Create a processed result before using it as the background-removal source.", true);
    return;
  }

  try {
    const payload = await runWithSimulatedProgress("Background Progress", "Separating foreground from background...", () => requestJson("/api/images/remove-background", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        image_id: state.imageId,
        source_version: sourceVersion,
        method: elements.backgroundMethod.value,
        background_mode: backgroundMode,
        background_color: elements.backgroundColor.value.toUpperCase(),
        blur_strength: blurStrength,
      }),
    }));

    updateProcessedPreview(payload.processed_url);
    setActiveTab("background");

    const modeLabels = {
      transparent: "transparent output",
      solid: `solid background ${elements.backgroundColor.value.toUpperCase()}`,
      blur: `blurred background (${elements.backgroundBlurInput.value})`,
    };
    const fallbackNote = payload.fallback_used ? ` Fallback applied from ${payload.requested_method} to ${payload.method}.` : "";
    const modelNote = payload.model_name ? ` Model: ${payload.model_name}.` : "";

    elements.analysisSummary.textContent = `Background separated using ${payload.method}. Result mode: ${modeLabels[payload.background_mode]}. Mask coverage ${(payload.mask_coverage * 100).toFixed(1)}%.${fallbackNote}${modelNote}`;
    setStatus("Background removal complete.");
  } catch (error) {
    setStatus(error.message, true);
  }
}

elements.tabButtons.forEach((button) => {
  button.addEventListener("click", () => {
    if (state.isLoading) {
      return;
    }
    setActiveTab(button.dataset.tab);
  });
});

elements.clusterRange.addEventListener("input", () => syncClusterInputs(elements.clusterRange, elements.clusterInput));
elements.clusterInput.addEventListener("input", () => syncClusterInputs(elements.clusterInput, elements.clusterRange));
elements.sharpenRange.addEventListener("input", () => syncSharpenInputs(elements.sharpenRange, elements.sharpenInput));
elements.sharpenInput.addEventListener("input", () => syncSharpenInputs(elements.sharpenInput, elements.sharpenRange));
elements.backgroundBlurRange.addEventListener("input", () => syncBackgroundBlurInputs(elements.backgroundBlurRange, elements.backgroundBlurInput));
elements.backgroundBlurInput.addEventListener("input", () => syncBackgroundBlurInputs(elements.backgroundBlurInput, elements.backgroundBlurRange));
elements.backgroundMode.addEventListener("change", toggleBackgroundModeControls);
elements.uploadButton.addEventListener("click", uploadImage);
elements.analyzeButton.addEventListener("click", analyzeImage);
elements.recolorButton.addEventListener("click", recolorImage);
elements.sharpenButton.addEventListener("click", sharpenImage);
elements.removeBackgroundButton.addEventListener("click", removeBackground);

elements.paletteContainer.addEventListener("input", (event) => {
  if (!(event.target instanceof HTMLInputElement) || event.target.dataset.targetColor === undefined) {
    return;
  }

  const card = event.target.closest(".palette-card");
  if (!card) {
    return;
  }

  const normalizedHex = event.target.value.toUpperCase();
  event.target.value = normalizedHex;
  updatePaletteCardVisual(card, normalizedHex);
});

elements.imageInput.addEventListener("change", () => {
  if (state.isLoading) {
    return;
  }

  const file = elements.imageInput.files?.[0];
  if (!file) {
    releaseLocalSelectionUrl();
    resetWorkflowState();
    elements.beforeImage.src = previewDefaults.before;
    elements.analysisSummary.textContent = "Upload an image to begin the workflow.";
    setStatus("Waiting for an image.");
    return;
  }

  releaseLocalSelectionUrl();
  state.localSelectionUrl = URL.createObjectURL(file);
  state.selectedFileName = file.name;
  resetWorkflowState();
  setActiveTab("recolor");
  elements.beforeImage.src = state.localSelectionUrl;
  elements.analysisSummary.textContent = `Selected ${file.name}. Upload it to start the workflow.`;
  setStatus(`Selected ${file.name}.`);
});

syncClusterInputs(elements.clusterInput, elements.clusterRange);
syncSharpenInputs(elements.sharpenInput, elements.sharpenRange);
syncBackgroundBlurInputs(elements.backgroundBlurInput, elements.backgroundBlurRange);
toggleBackgroundModeControls();
setActiveTab("recolor");
elements.beforeImage.src = previewDefaults.before;
elements.afterImage.src = previewDefaults.after;
resetDownloadLink();
hideProgress();
renderPalette([]);
refreshActionAvailability();
