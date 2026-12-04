"""Flask application entrypoint and API routes."""

from __future__ import annotations

from flask import Flask, jsonify, render_template, request
from werkzeug.exceptions import RequestEntityTooLarge

from config import Config
from services import ImageAnalysisService, ImageValidationError, validate_and_extract_image_info


def create_app(config_class: type[Config] = Config) -> Flask:
    """Create and configure the Flask application instance."""
    app = Flask(__name__)
    app.config.from_object(config_class)

    analysis_service = ImageAnalysisService()

    @app.get("/")
    def index():
        return render_template(
            "index.html",
            app_name=app.config["APP_NAME"],
            app_version=app.config["APP_VERSION"],
        )

    @app.get("/api/health")
    def health():
        return jsonify(
            {
                "status": "ok",
                "app": app.config["APP_NAME"],
                "version": app.config["APP_VERSION"],
                "detectors": [
                    {
                        "id": d.detector_id,
                        "name": d.name,
                        "version_target": d.version_target,
                        "enabled": d.enabled,
                    }
                    for d in analysis_service.detectors
                ],
            }
        )

    @app.post("/api/analyze")
    def analyze():
        if "image" not in request.files:
            return jsonify({"error": "Lütfen analiz edilecek bir görsel dosyası yükleyin."}), 400

        uploaded_file = request.files["image"]
        filename = uploaded_file.filename or ""
        file_bytes = uploaded_file.read()

        try:
            image_info = validate_and_extract_image_info(
                filename=filename,
                file_bytes=file_bytes,
                allowed_extensions=app.config["ALLOWED_EXTENSIONS"],
                allowed_formats=app.config["ALLOWED_FORMATS"],
            )
        except ImageValidationError as exc:
            return jsonify({"error": str(exc)}), 400

        payload = analysis_service.analyze_image(file_bytes, image_info)
        payload["version"] = app.config["APP_VERSION"]
        return jsonify(payload), 200

    @app.errorhandler(RequestEntityTooLarge)
    def handle_file_too_large(_err):
        max_mb = app.config["MAX_CONTENT_LENGTH"] // (1024 * 1024)
        return jsonify({"error": f"Dosya boyutu çok büyük. Maksimum izin verilen boyut: {max_mb} MB."}), 413

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)
