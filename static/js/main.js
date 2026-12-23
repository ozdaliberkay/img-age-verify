// Controller: wires user events to the API and the render functions.

import { analyzeImage, fetchHealth } from "./api.js";
import { $ } from "./ui/dom.js";
import { Overlay, paintFaceThumb } from "./ui/overlay.js";
import { renderAI, renderAll, renderForgery, renderHeader, renderMetadata, renderPeople, renderVerdict } from "./ui/render.js";

const views = { upload: $("uploadView"), loading: $("loadingView"), results: $("resultsView") };
const preview = $("previewImage");
const overlay = new Overlay(preview, $("overlayCanvas"));
const state = { objectUrl: null, payload: null, stepTimer: null };

function showView(name) {
    Object.entries(views).forEach(([key, el]) => el.classList.toggle("hidden", key !== name));
}

// ------------------------------------------------------------------ snackbar
function toast(message) {
    $("snackbarText").textContent = message;
    $("snackbar").hidden = false;
    clearTimeout(toast.timer);
    toast.timer = setTimeout(() => ($("snackbar").hidden = true), 7000);
}
$("snackbarClose").addEventListener("click", () => ($("snackbar").hidden = true));

// ------------------------------------------------------------------ loading steps (visual feedback while the server works)
function startSteps() {
    const items = [...document.querySelectorAll("#loadingSteps li")];
    let i = 0;
    const tick = () => {
        items.forEach((li, idx) => {
            li.classList.toggle("is-done", idx < i);
            li.classList.toggle("is-active", idx === i);
        });
        if (i < items.length - 1) i += 1;
    };
    tick();
    state.stepTimer = setInterval(tick, 900);
}
function stopSteps() {
    clearInterval(state.stepTimer);
}

// ------------------------------------------------------------------ analysis flow
async function handleFile(file) {
    if (!file) return;
    if (file.size > 16 * 1024 * 1024) {
        toast("Dosya 16 MB sınırını aşıyor.");
        return;
    }
    showView("loading");
    startSteps();
    try {
        const payload = await analyzeImage(file);
        if (state.objectUrl) URL.revokeObjectURL(state.objectUrl);
        state.objectUrl = URL.createObjectURL(file);
        state.payload = payload;
        await loadPreview(state.objectUrl);
        render(payload);
        showView("results");
        overlay.draw();
    } catch (err) {
        showView("upload");
        toast(err.message);
    } finally {
        stopSteps();
        $("fileInput").value = "";
    }
}

function loadPreview(url) {
    return new Promise((resolve) => {
        preview.onload = resolve;
        preview.onerror = resolve; // e.g. TIFF is not displayable in most browsers; results still render
        preview.src = url;
    });
}

function render(payload) {
    const { image, overall, people, results } = payload;
    renderHeader(image);
    renderVerdict(overall, people);
    renderPeople(people, results);
    renderAI(overall, results);
    renderForgery(results);
    renderMetadata(results);
    renderAll(results);
    overlay.setData(people);
    const forgery = results.find((r) => r.detector_id === "opencv_forgery_detector")?.details || {};
    overlay.setForgery(forgery.regions, forgery.match_lines);
    paintThumbnails(people.faces || []);
    selectTab($("tab-people"));
}

function paintThumbnails(faces) {
    if (!preview.naturalWidth) return;
    document.querySelectorAll("canvas[data-thumb]").forEach((c) => {
        paintFaceThumb(c, preview, faces[Number(c.dataset.thumb)].face_bbox);
    });
}

// Highlight a face on the image when its card is hovered / focused.
$("panel-people").addEventListener("pointerover", (e) => highlightFrom(e.target));
$("panel-people").addEventListener("focusin", (e) => highlightFrom(e.target));
$("panel-people").addEventListener("pointerleave", () => overlay.setHighlight(null));
function highlightFrom(target) {
    const card = target.closest?.(".person-card");
    overlay.setHighlight(card ? Number(card.dataset.face) : null);
}

// ------------------------------------------------------------------ tabs (WAI-ARIA pattern, arrow-key navigation)
const tabs = [...document.querySelectorAll('[role="tab"]')];
function selectTab(tab) {
    tabs.forEach((t) => {
        const selected = t === tab;
        t.setAttribute("aria-selected", String(selected));
        t.tabIndex = selected ? 0 : -1;
        $(t.getAttribute("aria-controls")).hidden = !selected;
    });
}
tabs.forEach((tab, i) => {
    tab.addEventListener("click", () => selectTab(tab));
    tab.addEventListener("keydown", (e) => {
        const step = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
        if (!step) return;
        const next = tabs[(i + step + tabs.length) % tabs.length];
        next.focus();
        selectTab(next);
    });
});

// ------------------------------------------------------------------ upload interactions
const dropZone = $("dropZone");
const fileInput = $("fileInput");
$("selectFileBtn").addEventListener("click", (e) => {
    e.stopPropagation();
    fileInput.click();
});
dropZone.addEventListener("click", () => fileInput.click());
dropZone.addEventListener("keydown", (e) => {
    if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        fileInput.click();
    }
});
fileInput.addEventListener("change", () => {
    void handleFile(fileInput.files?.[0]);
});
["dragenter", "dragover"].forEach((ev) =>
    dropZone.addEventListener(ev, (e) => {
        e.preventDefault();
        dropZone.classList.add("drag-over");
    })
);
["dragleave", "drop"].forEach((ev) => dropZone.addEventListener(ev, () => dropZone.classList.remove("drag-over")));
dropZone.addEventListener("drop", (e) => {
    e.preventDefault();
    void handleFile(e.dataTransfer?.files?.[0]);
});
document.addEventListener("paste", (e) => {
    const file = [...(e.clipboardData?.files || [])].find((f) => f.type.startsWith("image/"));
    if (file && views.loading.classList.contains("hidden")) void handleFile(file);
});

$("togglePersons").addEventListener("change", (e) => overlay.toggle("persons", e.target.checked));
$("toggleFaces").addEventListener("change", (e) => overlay.toggle("faces", e.target.checked));
$("toggleForgery").addEventListener("change", (e) => overlay.toggle("forgery", e.target.checked));

$("resetBtn").addEventListener("click", () => {
    state.payload = null;
    showView("upload");
    $("selectFileBtn").focus();
});

$("downloadBtn").addEventListener("click", () => {
    if (!state.payload) return;
    const slim = structuredClone(state.payload);
    slim.results.forEach((r) => delete r.details?.spectrum_image); // keep the report small
    const blob = new Blob([JSON.stringify(slim, null, 2)], { type: "application/json" });
    const a = Object.assign(document.createElement("a"), {
        href: URL.createObjectURL(blob),
        download: `${slim.image.filename.replace(/\.[^.]+$/, "")}-analiz.json`,
    });
    a.click();
    URL.revokeObjectURL(a.href);
});

// ------------------------------------------------------------------ theme + health
const root = document.documentElement;
function applyTheme(theme) {
    root.dataset.theme = theme;
    $("themeToggle").querySelector(".msr").textContent = theme === "dark" ? "light_mode" : "dark_mode";
    try {
        localStorage.setItem("theme", theme);
    } catch {
        /* storage unavailable */
    }
    overlay.draw();
}
let savedTheme = null;
try {
    savedTheme = localStorage.getItem("theme");
} catch {
    /* storage unavailable */
}
applyTheme(savedTheme || (matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark"));
$("themeToggle").addEventListener("click", () => applyTheme(root.dataset.theme === "dark" ? "light" : "dark"));

try {
    const h = await fetchHealth();
    $("healthChip").classList.add("is-ok");
    $("healthText").textContent = `${h.detectors.length} modül hazır`;
} catch {
    $("healthChip").classList.add("is-bad");
    $("healthText").textContent = "Sunucu yok";
}
