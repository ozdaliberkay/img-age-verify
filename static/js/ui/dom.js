// Small DOM helpers shared by every view (avoids repeated escaping / formatting code).

export const $ = (id) => document.getElementById(id);

export function esc(value) {
    return String(value ?? "")
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;")
        .replaceAll("'", "&#39;");
}

export const pct = (v, digits = 0) => (typeof v === "number" ? `%${(v * 100).toFixed(digits)}` : "–");

export const STATUS_LABELS = {
    completed: "Tamamlandı",
    planned: "Planlı",
    not_ready: "Model yok",
    error: "Hata",
};

export const VERDICT_LABELS = {
    ai_detected: "AI / Sahte",
    suspicious: "Şüpheli",
    clean: "Gerçek",
    unavailable: "Değerlendirilemedi",
};

// Per-module wording: a single module only says whether it found traces, not that the image is real.
const MODULE_VERDICT_LABELS = {
    ai_detected: "AI izi var",
    suspicious: "Şüpheli",
    clean: "İz yok",
    unavailable: "–",
};

// Classical forensics (US-2) finds copied regions, not AI traces.
const FORENSICS_VERDICT_LABELS = { ...MODULE_VERDICT_LABELS, ai_detected: "Kopya bölge var" };

const VERDICT_ICONS = { ai_detected: "gpp_bad", suspicious: "warning", clean: "verified", unavailable: "help" };

/** Badge for a detector result: status wins over verdict when the module did not run. */
export function badge(result) {
    // Informational modules (person count, age) do not vote on authenticity: show "Tamamlandı".
    const informational = result.category === "face_age";
    if (result.status === "completed" && informational) {
        return `<span class="badge tone-clean"><span class="msr">check_circle</span>${STATUS_LABELS.completed}</span>`;
    }
    const tone = result.status === "completed" ? result.verdict : result.status;
    const labels = result.category === "forensics" ? FORENSICS_VERDICT_LABELS : MODULE_VERDICT_LABELS;
    const text = result.status === "completed" ? labels[result.verdict] : STATUS_LABELS[result.status];
    let icon = "schedule";
    if (result.status === "completed") {
        icon = VERDICT_ICONS[result.verdict];
    } else if (result.status === "error") {
        icon = "error";
    }
    return `<span class="badge tone-${esc(tone)}"><span class="msr">${icon}</span>${esc(text)}</span>`;
}

export function verdictBadge(verdict) {
    return `<span class="msr">${VERDICT_ICONS[verdict] || "help"}</span>${esc(VERDICT_LABELS[verdict] || verdict)}`;
}

/** Colour for a 0..1 AI probability (green -> amber -> red). */
export function scoreColor(score) {
    if (typeof score !== "number") return "var(--muted)";
    if (score >= 0.7) return "var(--bad)";
    if (score >= 0.5) return "var(--warn)";
    return "var(--ok)";
}

export function emptyState(icon, text) {
    return `<div class="empty"><span class="msr">${icon}</span>${esc(text)}</div>`;
}
