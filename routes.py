
import io
from pathlib import Path

from flask import (
    Blueprint,
    jsonify,
    request,
    send_file,
    send_from_directory
)
from werkzeug.utils import secure_filename

from . import core

bp = Blueprint("main", __name__)

BASE_DIR = Path(__file__).resolve().parent


# =====================================
# FRONTEND FILES
# =====================================

@bp.get("/")
def home():
    return send_from_directory(BASE_DIR, "index.html")


@bp.get("/app.js")
def frontend_js():
    return send_from_directory(BASE_DIR, "app.js")


@bp.get("/style.css")
def frontend_css():
    return send_from_directory(BASE_DIR, "style.css")


# =====================================
# HEALTH CHECK
# =====================================

@bp.get("/api/health")
def health():
    return jsonify({
        "status": "online",
        "application": "STEG-X",
        "version": "1.0"
    })


# =====================================
# HIDE DATA
# =====================================

@bp.post("/api/hide")
def hide():
    carrier = request.files.get("file")

    if not carrier:
        return jsonify(error="Choose a carrier file."), 400

    kind = request.form.get("kind", "image").lower()

    try:
        carrier_data = carrier.read()

        if not carrier_data:
            raise ValueError("The carrier file is empty.")

        if kind == "image":
            payload_file = request.files.get("payload")
            message = request.form.get("message", "")

            if payload_file:
                payload_data = payload_file.read()

                if not payload_data:
                    raise ValueError("The payload file is empty.")

                result = core.image_encode(
                    carrier_data,
                    payload_data
                )

            elif message:
                result = core.image_encode(
                    carrier_data,
                    message
                )

            else:
                raise ValueError(
                    "Enter a message or select a payload file."
                )

            return send_file(
                io.BytesIO(result),
                mimetype="application/octet-stream",
                as_attachment=True,
                download_name="stegx_encoded.png"
            )

        message = request.form.get("message", "")

        if not message:
            raise ValueError("Enter a message.")

        functions = {
            "audio": core.wav_encode,
            "video": core.video_encode,
            "text": core.text_encode,
            "document": core.pdf_encode,
            "network": core.pcap_encode
        }

        if kind not in functions:
            raise ValueError("Unsupported module.")

        result = functions[kind](carrier_data, message)

        extensions = {
            "audio": "wav",
            "video": "avi",
            "text": "txt",
            "document": "pdf",
            "network": "pcap"
        }

        extension = extensions[kind]

        return send_file(
            io.BytesIO(result),
            mimetype="application/octet-stream",
            as_attachment=True,
            download_name=f"stegx_encoded.{extension}"
        )

    except Exception as error:
        return jsonify(error=str(error)), 400


# =====================================
# EXTRACT DATA
# =====================================

@bp.post("/api/extract")
def extract():
    uploaded = request.files.get("file")

    if not uploaded:
        return jsonify(error="Choose an encoded carrier file."), 400

    kind = request.form.get("kind", "image").lower()

    try:
        raw = uploaded.read()

        if not raw:
            raise ValueError("The uploaded file is empty.")

        functions = {
            "image": core.image_decode,
            "audio": core.wav_decode,
            "video": core.video_decode,
            "text": core.text_decode,
            "document": core.pdf_decode,
            "network": core.pcap_decode
        }

        if kind not in functions:
            raise ValueError("Unsupported module.")

        recovered = functions[kind](raw)

        if isinstance(recovered, bytes):
            return send_file(
                io.BytesIO(recovered),
                mimetype="application/octet-stream",
                as_attachment=True,
                download_name="stegx_recovered.bin"
            )

        return jsonify(message=str(recovered))

    except Exception as error:
        return jsonify(error=str(error)), 400


# =====================================
# FORENSIC ANALYSIS
# =====================================

@bp.post("/api/analyze")
def analyze():
    uploaded = request.files.get("file")

    if not uploaded:
        return jsonify(error="Choose a file to analyze."), 400

    try:
        raw = uploaded.read()

        if not raw:
            raise ValueError("The uploaded file is empty.")

        filename = secure_filename(
            uploaded.filename or "evidence.bin"
        )

        result = core.analyze(raw, filename)

        return jsonify(result)

    except Exception as error:
        return jsonify(error=str(error)), 400
