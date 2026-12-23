"""Flask application entrypoint and API routes."""

from __future__ import annotations

import os

from flask import Flask, jsonify, render_template, request
from flask_wtf.csrf import CSRFError, CSRFProtect
from werkzeug.exceptions import RequestEntityTooLarge

from config import Config
from services import (
    ImageAnalysisService,
    ImageValidationError,
    validate_and_extract_image_info,
)


def create_app(config_class: type[Config] = Config) -> Flask:
    """Create and configure the Flask application instance."""
    flask_app = Flask(__name__)
    flask_app.config.from_object(config_class)
    CSRFProtect(flask_app)

    analysis_service = ImageAnalysisService()

    @flask_app.get("/")
    def index():
        return render_template(
            "index.html",
            app_name=flask_app.config["APP_NAME"],
            app_version=flask_app.config["APP_VERSION"],
        )

    @flask_app.get("/api/health")
    def health():
        return jsonify(
            {
                "status": "ok",
                "app": flask_app.config["APP_NAME"],
                "version": flask_app.config["APP_VERSION"],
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

    @flask_app.post("/api/analyze")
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
                allowed_extensions=flask_app.config["ALLOWED_EXTENSIONS"],
                allowed_formats=flask_app.config["ALLOWED_FORMATS"],
            )
        except ImageValidationError as exc:
            return jsonify({"error": str(exc)}), 400

        payload = analysis_service.analyze_image(file_bytes, image_info)
        payload["version"] = flask_app.config["APP_VERSION"]
        return jsonify(payload), 200

    @flask_app.errorhandler(RequestEntityTooLarge)
    def handle_file_too_large(_err):
        max_mb = flask_app.config["MAX_CONTENT_LENGTH"] // (1024 * 1024)
        return jsonify({"error": f"Dosya boyutu çok büyük. Maksimum izin verilen boyut: {max_mb} MB."}), 413

    @flask_app.errorhandler(CSRFError)
    def handle_csrf_error(_err):
        return jsonify({"error": "Güvenlik doğrulaması (CSRF) başarısız oldu. Sayfayı yenileyip tekrar deneyin."}), 400

    return flask_app


app = create_app()

if __name__ == "__main__":
    debug_mode = os.environ.get("FLASK_DEBUG", "false").lower() == "true"
    app.run(debug=debug_mode, host="127.0.0.1", port=5000)
