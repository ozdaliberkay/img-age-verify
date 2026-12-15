// Data-access layer: the only place that talks to the Flask API.

export async function analyzeImage(file) {
    const formData = new FormData();
    formData.append("image", file);
    let response;
    try {
        response = await fetch("/api/analyze", { method: "POST", body: formData });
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
