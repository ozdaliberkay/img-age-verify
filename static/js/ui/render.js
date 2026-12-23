// Presentation layer: turns the API payload into HTML for each results section.

import { $, badge, emptyState, esc, pct, scoreColor, verdictBadge } from "./dom.js";

const GAUGE_LENGTH = 326.73; // 2 * PI * r (r = 52)
const AI_IDS = ["ai_cnn_detector", "ai_secondary_detector", "frequency_ai_detector"];

const byId = (results, id) => results.find((r) => r.detector_id === id);

// ------------------------------------------------------------------ header + info
export function renderHeader(image) {
    $("resultFilename").textContent = image.filename;
    $("resultMeta").textContent = `${image.format} · ${image.resolution} · ${image.file_size_human}`;
    const rows = [
        ["Format", image.format],
        ["MIME", image.mime_type],
        ["Boyut", image.file_size_human],
        ["Çözünürlük", image.resolution],
        ["Renk modu", image.mode],
        ["Animasyon", image.is_animated ? `Evet (${image.frame_count} kare)` : "Hayır"],
    ];
    $("infoGrid").innerHTML = rows
        .map(([k, v]) => `<div><dt>${esc(k)}</dt><dd title="${esc(v)}">${esc(v)}</dd></div>`)
        .join("");
}

// ------------------------------------------------------------------ verdict
export function renderVerdict(overall, people) {
    const p = overall.ai_probability;
    const value = $("gaugeValue");
    value.style.stroke = scoreColor(p);
    requestAnimationFrame(() => {
        value.style.strokeDashoffset = typeof p === "number" ? GAUGE_LENGTH * (1 - p) : GAUGE_LENGTH;
    });
    $("gaugeText").textContent = pct(p);
    $("gauge").setAttribute("aria-label", `AI olasılığı ${pct(p)}`);

    $("verdictCard").className = `card verdict-card tone-border-${overall.verdict}`;
    const badgeEl = $("verdictBadge");
    badgeEl.className = `badge tone-${overall.verdict}`;
    badgeEl.innerHTML = verdictBadge(overall.verdict);
    $("verdictTitle").textContent = overall.label;
    $("verdictDescription").textContent = overall.description;

    const chips = [
        ["groups", people.person_count ?? "–", "kişi"],
        ["face", (people.faces || []).length, "yüz"],
        ["check_circle", overall.active_detector_count, "aktif modül"],
    ];
    if (overall.not_ready_detector_count) chips.push(["model_training", overall.not_ready_detector_count, "model bekliyor"]);
    $("statRow").innerHTML = chips
        .map(([icon, n, label]) => `<span class="chip"><span class="msr">${icon}</span><strong>${esc(n)}</strong> ${esc(label)}</span>`)
        .join("");
}

// ------------------------------------------------------------------ people & age (US-5 / US-6)
export function renderPeople(people, results) {
    const panel = $("panel-people");
    const personResult = byId(results, "person_count_detector");
    const ageResult = byId(results, "age_estimation_detector");
    const faces = people.faces || [];

    const tiles = `
        <div class="tiles">
            <div class="tile"><strong>${esc(people.person_count ?? "–")}</strong><span>Tespit edilen kişi</span></div>
            <div class="tile"><strong>${faces.length}</strong><span>Yaşı tahmin edilen yüz</span></div>
            <div class="tile"><strong>${esc(people.minor_count ?? "–")}</strong><span>18 yaş altı (tahmini)</span></div>
        </div>`;

    const problems = [personResult, ageResult]
        .filter((r) => r && r.status !== "completed")
        .map((r) => `<div class="callout"><span class="msr">info</span><div><strong>${esc(r.name)}:</strong> ${esc(r.summary)}</div></div>`)
        .join("");

    const cards = faces.length
        ? `<div class="person-list">${faces.map(personCard).join("")}</div>`
        : emptyState("face_retouching_off", ageResult?.summary || "Yüz bulunamadı.");

    const noFace = (ageResult?.details?.persons_without_face || []);
    const noFaceLabels = noFace.map((i) => `#${i}`).join(", ");
    const note = noFace.length
        ? `<div class="callout"><span class="msr">visibility_off</span><div>Yüzü görünmeyen kişiler: ${noFaceLabels}. Bu kişiler için yaş tahmini yapılamadı.</div></div>`
        : "";

    panel.innerHTML = tiles + problems + cards + note;
}

function personCard(face, i) {
    const who = face.person_index ? `Kişi #${face.person_index}` : `Yüz #${i + 1}`;
    const probs = face.bucket_probabilities || [];
    const max = Math.max(...probs.map((b) => b.p), 0.0001);
    const bars = probs
        .map((b) => `<div class="${b.range === face.age_range ? "is-top" : ""}" style="height:${Math.max(4, (b.p / max) * 100)}%" title="${esc(b.range)}: ${pct(b.p)}"></div>`)
        .join("");
    const labels = probs.map((b) => `<span>${esc(b.range.split("-")[0])}</span>`).join("");
    return `
        <button type="button" class="person-card" data-face="${i}" aria-label="${esc(who)}, yaklaşık ${face.age_estimate} yaş">
            <canvas data-thumb="${i}"></canvas>
            <div>
                <h4>${esc(who)}</h4>
                <div class="person-age">~${esc(face.age_estimate)} <small>yaş</small></div>
                <div class="module-meta">${esc(face.age_range)} · güven ${pct(face.confidence)}</div>
            </div>
            <div class="hist" aria-hidden="true">${bars}</div>
            <div class="hist-labels" aria-hidden="true">${labels}</div>
        </button>`;
}

// ------------------------------------------------------------------ AI forgery (US-3)
export function renderAI(overall, results) {
    const panel = $("panel-ai");
    const modules = AI_IDS.map((id) => byId(results, id)).filter(Boolean);
    const notReady = modules.filter((r) => r.status === "not_ready");

    const voteBars = (overall.votes || [])
        .map((v) => meter(`${v.name} (ağırlık ${v.weight})`, v.score))
        .join("");
    const voteMode = overall.metadata_evidence ? "metadata kanıtı öncelikli" : "soft voting";
    const votes = (overall.votes || []).length
        ? `<div class="module is-muted"><div class="module-head"><h4>Ağırlıklı oylama</h4><span class="module-meta">${voteMode}</span></div>
            ${voteBars}</div>`
        : "";

    const notReadyNames = notReady.map((r) => esc(r.details.algorithm)).join(" ve ");
    const hint = notReady.length
        ? `<div class="callout"><span class="msr">model_training</span><div>${notReadyNames} modeli henüz eğitilmemiş. Eğitmek için:<br><code>python scripts/train_ai_detectors.py --data &lt;CIFAKE_klasörü&gt;</code></div></div>`
        : "";

    panel.innerHTML = votes + hint + modules.map(aiModule).join("");
}

function aiModule(r) {
    const d = r.details || {};
    const spectrum = d.spectrum_image
        ? `<div class="spectrum"><img src="${d.spectrum_image}" alt="Görselin Fourier güç spektrumu"><p>Fourier güç spektrumu. Merkez düşük frekanslardır. Merkez dışındaki düzenli parlak noktalar, üretici modellerin yukarı örnekleme izine işaret eder.</p></div>`
        : "";
    return `
        <article class="module ${r.status !== "completed" ? "is-muted" : ""}">
            <div class="module-head">
                <div><h4>${esc(r.name)}</h4><div class="module-meta">${esc(d.algorithm || r.category)}${d.elapsed_ms != null ? ` · ${d.elapsed_ms} ms` : ""}</div></div>
                ${badge(r)}
            </div>
            <p>${esc(r.summary)}</p>
            ${r.status === "completed" ? meter("AI üretimi olasılığı", r.score) : ""}
            ${spectrum}
            ${findings(r)}
        </article>`;
}

function meter(label, score) {
    return `
        <div class="meter">
            <div><div class="module-meta" style="margin-bottom:4px">${esc(label)}</div>
                <div class="meter-bar"><span style="width:${(score || 0) * 100}%;background:${scoreColor(score)}"></span></div></div>
            <span class="meter-value">${pct(score, 1)}</span>
        </div>`;
}

function findings(r) {
    const items = (r.findings || []).filter((f) => f !== r.summary);
    if (!items.length) return "";
    const listItems = items.map((f) => `<li>${esc(f)}</li>`).join("");
    return `<ul>${listItems}</ul>`;
}

// ------------------------------------------------------------------ classical forgery (US-2)
export function renderForgery(results) {
    const panel = $("panel-forgery");
    const r = byId(results, "opencv_forgery_detector");
    if (!r) {
        panel.innerHTML = emptyState("gpp_bad", "Klasik sahtecilik modülü çalışmadı.");
        return;
    }
    const d = r.details || {};
    const algos = d.algorithms || [];
    const regions = d.regions || [];

    const table = algos.length
        ? `<table class="algo-table">
            <thead><tr><th>Algoritma</th><th>Anahtar nokta</th><th>Aday eşleşme</th><th>En büyük küme</th><th>Sonuç</th></tr></thead>
            <tbody>${algos.map(algoRow).join("")}</tbody>
        </table>
        <div class="module-meta" style="margin-top:6px">Bir bölgenin kopya sayılması için en az ${esc(d.min_inliers)} tutarlı eşleşme (RANSAC inlier) gerekir.</div>`
        : "";

    let list = "";
    if (regions.length) {
        const regionHtml = regions.map(regionItem).join("");
        list = `<div class="region-list">${regionHtml}</div>`;
    } else if (r.status === "completed" && r.score != null) {
        list = emptyState("gpp_good", "Görselin içinde birbirinin kopyası olan bölge bulunamadı.");
    }

    panel.innerHTML = `
        <article class="module ${r.status !== "completed" ? "is-muted" : ""}">
            <div class="module-head">
                <div><h4>${esc(r.name)}</h4><div class="module-meta">${esc(d.algorithm || r.category)}${d.elapsed_ms != null ? ` · ${d.elapsed_ms} ms` : ""}</div></div>
                ${badge(r)}
            </div>
            <p>${esc(r.summary)}</p>
            ${r.status === "completed" && r.score != null ? meter("Kopyala-yapıştır (sahtecilik) olasılığı", r.score) : ""}
            ${table}
        </article>
        ${list}
        <div class="callout"><span class="msr">info</span><div>Görsel kendi anahtar noktalarıyla eşleştirilir; aynı dönüşümle (kayma, dönme, ölçek) birbirine uyan çok sayıda nokta çifti, bir bölgenin kopyalanıp başka yere yapıştırıldığını gösterir. Hangi bölgenin yapıştırıldığı, yapıştırma sınırında oluşan dikiş izinden belirlenir: kaynak bölge kesikli, yapıştırılan kopya düz çerçeveyle gösterilir. Dikiş izi yeterince belirgin değilse iki bölge de kesikli çizilir ve yön “belirsiz” yazılır.</div></div>`;
}

function algoRow(a) {
    let result = "temiz";
    if (a.error) {
        result = "çalışmadı";
    } else if (a.detected) {
        result = "kopya var";
    }
    return `<tr class="${a.detected ? "is-hit" : ""}"><td>${esc(a.algorithm)}</td><td>${esc(a.keypoints)}</td><td>${esc(a.candidate_pairs)}</td><td>${esc(a.best_inliers)}</td><td>${esc(result)}</td></tr>`;
}

function regionItem(g) {
    const t = g.transform || {};
    const fmt = (v, digits = 0) => (v >= 0 ? "+" : "") + Number(v).toFixed(digits);
    return `
        <div class="region-item">
            <strong>#${esc(g.index)}</strong>
            <div>${esc(g.algorithm)} · ${esc(g.inliers)} eşleşen nokta çifti · ${g.direction_known === false ? "kaynak/kopya yönü belirsiz" : "kaynak → kopya"}</div>
            <div class="module-meta">kayma (${esc(fmt(t.dx))}, ${esc(fmt(t.dy))}) px · dönme ${esc(fmt(t.rotation_deg))}° · ölçek ×${esc(Number(t.scale).toFixed(2))}</div>
        </div>`;
}

// ------------------------------------------------------------------ metadata (US-4)
export function renderMetadata(results) {
    const r = byId(results, "metadata_ai_detector");
    if (!r) {
        $("panel-meta").innerHTML = emptyState("sell", "Metadata modülü çalışmadı.");
        return;
    }
    const fields = Object.entries(r.details?.extracted_fields || {});
    const rows = fields.map(([k, v]) => `<tr><th>${esc(k)}</th><td>${esc(v)}</td></tr>`).join("");
    const table = fields.length
        ? `<table class="kv-table"><tbody>${rows}</tbody></table>`
        : emptyState("description", "Dosyada okunabilir metadata alanı yok.");
    $("panel-meta").innerHTML = `
        <article class="module">
            <div class="module-head"><h4>${esc(r.name)}</h4>${badge(r)}</div>
            <p>${esc(r.summary)}</p>${findings(r)}
        </article>${table}`;
}

// ------------------------------------------------------------------ all modules
export function renderAll(results) {
    $("panel-all").innerHTML = `<div>${results
        .map(
            (r) => `
            <div class="compact-row">
                <div><strong>${esc(r.name)}</strong><div class="module-meta">${esc(r.detector_id)} · ${esc(r.version_target)}</div></div>
                <span class="module-meta">${r.details?.elapsed_ms != null ? `${r.details.elapsed_ms} ms` : ""}</span>
                ${badge(r)}
            </div>`
        )
        .join("")}</div>`;
}
