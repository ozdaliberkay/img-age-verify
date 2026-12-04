(() => {
    const dropZone = document.getElementById("dropZone");
    const fileInput = document.getElementById("fileInput");
    const selectFileBtn = document.getElementById("selectFileBtn");
    const resetBtn = document.getElementById("resetBtn");

    const errorAlert = document.getElementById("errorAlert");
    const errorMessage = document.getElementById("errorMessage");
    const loadingState = document.getElementById("loadingState");
    const resultsWorkspace = document.getElementById("resultsWorkspace");

    const previewImage = document.getElementById("previewImage");
    const infoFilename = document.getElementById("infoFilename");
    const infoFormat = document.getElementById("infoFormat");
    const infoSize = document.getElementById("infoSize");
    const infoResolution = document.getElementById("infoResolution");
    const infoMode = document.getElementById("infoMode");
    const infoAnimated = document.getElementById("infoAnimated");

    const overallBanner = document.getElementById("overallBanner");
    const overallBadge = document.getElementById("overallBadge");
    const overallCounts = document.getElementById("overallCounts");
    const overallTitle = document.getElementById("overallTitle");
    const overallDescription = document.getElementById("overallDescription");

    const activeCards = document.getElementById("activeCards");
    const plannedCards = document.getElementById("plannedCards");

    let currentObjectUrl = null;

    const VERDICT_LABELS = {
        ai_detected: "AI İzi Tespit Edildi",
        suspicious: "Şüpheli",
        clean: "Temiz",
        unavailable: "Planlı",
    };

    function showError(msg) {
        errorMessage.textContent = msg;
        errorAlert.classList.remove("hidden");
    }

    function clearError() {
        errorMessage.textContent = "";
        errorAlert.classList.add("hidden");
    }

    function setLoading(isLoading) {
        loadingState.classList.toggle("hidden", !isLoading);
    }

    function escapeHtml(value) {
        const div = document.createElement("div");
        div.textContent = String(value ?? "");
        return div.innerHTML;
    }

    function renderImageInfo(image) {
        infoFilename.textContent = image.filename;
        infoFormat.textContent = image.format;
        infoSize.textContent = image.file_size_human;
        infoResolution.textContent = image.resolution;
        infoMode.textContent = image.mode;
        infoAnimated.textContent = image.is_animated ? `Evet (${image.frame_count} kare)` : "Hayır";
    }

    function renderOverall(overall) {
        overallBanner.className = `card overall-banner verdict-${overall.verdict}`;
        overallBadge.className = `status-badge badge-${overall.verdict}`;
        overallBadge.textContent = VERDICT_LABELS[overall.verdict] || overall.verdict;
        overallCounts.textContent = `${overall.active_detector_count} aktif · ${overall.planned_detector_count} planlı modül`;
        overallTitle.textContent = overall.label;
        overallDescription.textContent = overall.description;
    }

    function buildDetectorCard(item) {
        const isPlanned = item.status === "planned";
        const badgeClass = isPlanned ? "badge-planned" : `badge-${item.verdict}`;
        const badgeText = isPlanned
            ? `${item.version_target} Planlı`
            : VERDICT_LABELS[item.verdict] || item.verdict;

        const findingsHtml = (item.findings || [])
            .map((f) => `<li>${escapeHtml(f)}</li>`)
            .join("");

        let metadataDetailsHtml = "";
        const extracted = item.details && item.details.extracted_fields;
        if (!isPlanned && extracted && Object.keys(extracted).length > 0) {
            const rows = Object.entries(extracted)
                .map(
                    ([k, v]) =>
                        `<tr><th>${escapeHtml(k)}</th><td>${escapeHtml(v)}</td></tr>`
                )
                .join("");
            metadataDetailsHtml = `
                <details class="metadata-details">
                    <summary>Okunan Metadata Alanları (${Object.keys(extracted).length})</summary>
                    <table class="metadata-table">
                        <tbody>${rows}</tbody>
                    </table>
                </details>
            `;
        }

        const confidenceText =
            typeof item.confidence === "number"
                ? ` · Güven Skoru: %${Math.round(item.confidence * 100)}`
                : "";

        return `
            <article class="detector-card ${isPlanned ? "is-planned" : ""}">
                <div class="detector-top">
                    <div>
                        <h4 class="detector-title">${escapeHtml(item.name)}</h4>
                        <div class="detector-meta">Hedef: ${escapeHtml(item.version_target)}${confidenceText}</div>
                    </div>
                    <span class="status-badge ${badgeClass}">${escapeHtml(badgeText)}</span>
                </div>
                <p class="detector-summary">${escapeHtml(item.summary)}</p>
                ${findingsHtml ? `<ul class="findings-list">${findingsHtml}</ul>` : ""}
                ${metadataDetailsHtml}
            </article>
        `;
    }

    function renderResults(payload) {
        renderImageInfo(payload.image);
        renderOverall(payload.overall);

        const active = payload.results.filter((r) => r.status !== "planned");
        const planned = payload.results.filter((r) => r.status === "planned");

        activeCards.innerHTML = active.map(buildDetectorCard).join("");
        plannedCards.innerHTML = planned.map(buildDetectorCard).join("");

        resultsWorkspace.classList.remove("hidden");
    }

    async function handleFileUpload(file) {
        if (!file) return;

        clearError();
        setLoading(true);

        if (currentObjectUrl) {
            URL.revokeObjectURL(currentObjectUrl);
        }
        currentObjectUrl = URL.createObjectURL(file);
        previewImage.src = currentObjectUrl;

        const formData = new FormData();
        formData.append("image", file);

        try {
            const response = await fetch("/api/analyze", {
                method: "POST",
                body: formData,
            });
            const data = await response.json();

            if (!response.ok) {
                resultsWorkspace.classList.add("hidden");
                showError(data.error || "Görsel analiz edilirken bir hata oluştu.");
                return;
            }

            renderResults(data);
        } catch (err) {
            resultsWorkspace.classList.add("hidden");
            showError("Sunucuya bağlanılamadı. Lütfen uygulamanın çalıştığından emin olun.");
        } finally {
            setLoading(false);
        }
    }

    selectFileBtn.addEventListener("click", (e) => {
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
        if (fileInput.files && fileInput.files[0]) {
            handleFileUpload(fileInput.files[0]);
        }
    });

    dropZone.addEventListener("dragover", (e) => {
        e.preventDefault();
        dropZone.classList.add("drag-over");
    });

    dropZone.addEventListener("dragleave", () => {
        dropZone.classList.remove("drag-over");
    });

    dropZone.addEventListener("drop", (e) => {
        e.preventDefault();
        dropZone.classList.remove("drag-over");
        const droppedFile = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
        if (droppedFile) {
            handleFileUpload(droppedFile);
        }
    });

    resetBtn.addEventListener("click", () => {
        fileInput.value = "";
        clearError();
        resultsWorkspace.classList.add("hidden");
    });
})();
