
import io
import os

from flask import (
    Blueprint,
    request,
    send_file,
    jsonify
)
from werkzeug.utils import secure_filename

from . import core


bp = Blueprint("main", __name__)

MAX_FILE_SIZE = 100 * 1024 * 1024


def error_response(message, status=400):
    return jsonify({"error": str(message)}), status


def get_safe_filename(filename, fallback):
    filename = secure_filename(filename or fallback)
    return filename or fallback


def check_size(data):
    if len(data) > MAX_FILE_SIZE:
        raise ValueError("File exceeds the 100 MB upload limit.")

    if not data:
        raise ValueError("Uploaded file is empty.")


def make_download(data, filename, mimetype="application/octet-stream"):
    return send_file(
        io.BytesIO(data),
        as_attachment=True,
        download_name=filename,
        mimetype=mimetype
    )


@bp.get("/")
def home():
    return jsonify({
        "application": "STEG-X",
        "status": "running",
        "version": "2.0",
        "message": "STEG-X API is ready."
    })


# ============================================================
# HIDE FILE OR MESSAGE
# ============================================================

@bp.post("/api/hide")
def hide():

    carrier = request.files.get("file")

    if not carrier:
        return error_response("Choose a carrier file.")

    try:
        carrier_raw = carrier.read()
        check_size(carrier_raw)

        kind = request.form.get("kind", "image").lower().strip()

        payload_file = request.files.get("payload")
        message = request.form.get("message", "")

        if payload_file and payload_file.filename:
            payload = payload_file.read()
            check_size(payload)

            payload_name = get_safe_filename(
                payload_file.filename,
                "hidden_file.bin"
            )

        elif message:
            payload = message.encode("utf-8")
            payload_name = "hidden_message.txt"

        else:
            return error_response(
                "Choose a payload file or enter a message."
            )

        # Image mode: PNG/JPEG carrier with binary payload.
        if kind == "image":

            result = core.image_encode(
                carrier_raw,
                payload
            )

            carrier_name = get_safe_filename(
                carrier.filename,
                "carrier"
            )

            extension = os.path.splitext(carrier_name)[1].lower()

            if extension not in (".png", ".jpg", ".jpeg"):
                extension = ".png"

            output_name = "stegx_encoded" + extension

        # Legacy modules: text message only.
        else:

            if payload_file and payload_file.filename:
                return error_response(
                    "Binary file payload is currently supported "
                    "only in image mode."
                )

            functions = {
                "audio": core.wav_encode,
                "video": core.video_encode,
                "text": core.text_encode,
                "document": core.pdf_encode,
                "network": core.pcap_encode
            }

            if kind not in functions:
                return error_response("Unsupported module.")

            result = functions[kind](
                carrier_raw,
                message
            )

            extensions = {
                "audio": ".wav",
                "video": ".avi",
                "text": ".txt",
                "document": ".pdf",
                "network": ".pcap"
            }

            output_name = "stegx_encoded" + extensions[kind]

        return make_download(result, output_name)

    except ValueError as exc:
        return error_response(exc)

    except Exception:
        bp.logger.exception("STEG-X hide operation failed.")
        return error_response(
            "Hide operation failed. Check the carrier and payload files.",
            500
        )


# ============================================================
# EXTRACT FILE OR MESSAGE
# ============================================================

@bp.post("/api/extract")
def extract():

    uploaded = request.files.get("file")

    if not uploaded:
        return error_response("Choose an encoded carrier file.")

    try:
        raw = uploaded.read()
        check_size(raw)

        kind = request.form.get("kind", "image").lower().strip()

        if kind == "image":

            payload = core.image_decode(raw)

            return make_download(
                payload,
                "stegx_recovered.bin"
            )

        functions = {
            "audio": core.wav_decode,
            "video": core.video_decode,
            "text": core.text_decode,
            "document": core.pdf_decode,
            "network": core.pcap_decode
        }

        if kind not in functions:
            return error_response("Unsupported module.")

        payload = functions[kind](raw)

        return make_download(
            payload,
            "stegx_recovered.bin"
        )

    except ValueError as exc:
        return error_response(exc)

    except Exception:
        bp.logger.exception("STEG-X extraction failed.")
        return error_response(
            "Extraction failed. The file may be damaged or unsupported.",
            500
        )


# ============================================================
# FORENSIC ANALYSIS
# ============================================================

@bp.post("/api/analyze")
def analyze():

    uploaded = request.files.get("file")

    if not uploaded:
        return error_response("Choose a file to analyze.")

    try:
        raw = uploaded.read()
        check_size(raw)

        filename = get_safe_filename(
            uploaded.filename,
            "uploaded-file"
        )

        result = core.analyze(raw, filename)

        return jsonify(result)

    except ValueError as exc:
        return error_response(exc)

    except Exception:
        bp.logger.exception("STEG-X forensic analysis failed.")
        return error_response(
            "Forensic analysis failed.",
            500
        )


# ============================================================
# API HEALTH CHECK
# ============================================================

@bp.get("/api/health")
def health():

    return jsonify({
        "status": "ok",
        "application": "STEG-X",
        "image_formats": ["PNG", "JPEG"],
        "binary_payload": True,
        "max_upload_bytes": MAX_FILE_SIZE
    })
