// Data-access layer: the only place that talks to the Flask API.

export async function analyzeImage(file) {
    const formData = new FormData();
    formData.append("image", file);
    const csrfToken = document.querySelector('meta[name="csrf-token"]')?.getAttribute("content") || "";
    const headers = csrfToken ? { "X-CSRFToken": csrfToken } : {};
    let response;
    try {
        response = await fetch("/api/analyze", { method: "POST", body: formData, headers });
    } catch {
        throw new Error("Sunucuya bağlanılamadı. Uygulamanın çalıştığından emin olun.");
    }
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
        throw new Error(data.error || "Görsel analiz edilirken bir hata oluştu.");
    }
    return data;
}

export async function fetchHealth() {
    const response = await fetch("/api/health");
    if (!response.ok) throw new Error("health check failed");
    return response.json();
}
