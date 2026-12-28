
import os
from pathlib import Path

from flask import Flask, jsonify
from flask_cors import CORS

from routes import bp


BASE_DIR = Path(__file__).resolve().parent


def create_app():
    app = Flask(
        __name__,
        static_folder=None
    )

    app.config.update(
        MAX_CONTENT_LENGTH=100 * 1024 * 1024,
        MAX_FORM_MEMORY_SIZE=2 * 1024 * 1024,
        MAX_FORM_PARTS=1000,
        JSON_SORT_KEYS=False
    )

    # Allow the GitHub Pages frontend to access this backend.
    CORS(
        app,
        resources={
            r"/api/*": {
                "origins": [
                    "https://aakash2005ak17-hub.github.io"
                ]
            }
        }
    )

    app.register_blueprint(bp)

    @app.errorhandler(413)
    def file_too_large(error):
        return jsonify({
            "error": "Uploaded file exceeds the 100 MB limit."
        }), 413

    @app.errorhandler(404)
    def not_found(error):
        return jsonify({
            "error": "Requested endpoint was not found."
        }), 404

    @app.errorhandler(500)
    def internal_error(error):
        app.logger.exception("STEG-X internal server error")

        return jsonify({
            "error": "Internal server error. Check Render logs."
        }), 500

    return app


app = create_app()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))

    app.run(
        host="0.0.0.0",
        port=port,
        debug=False
    )
