
from flask import Flask, jsonify
from .routes import bp


def create_app():
    app = Flask(__name__)

    app.config.update(
        MAX_CONTENT_LENGTH=100 * 1024 * 1024,
        MAX_FORM_MEMORY_SIZE=2 * 1024 * 1024,
        MAX_FORM_PARTS=1000,
        JSON_SORT_KEYS=False,
        PROPAGATE_EXCEPTIONS=False
    )

    app.register_blueprint(bp)

    @app.errorhandler(413)
    def request_entity_too_large(error):
        return jsonify({
            "error": "Upload exceeds the 100 MB limit."
        }), 413

    @app.errorhandler(404)
    def not_found(error):
        return jsonify({
            "error": "Requested STEG-X endpoint was not found."
        }), 404

    @app.errorhandler(500)
    def internal_error(error):
        app.logger.exception("Unexpected STEG-X server error.")

        return jsonify({
            "error": "Internal server error."
        }), 500

    return app
