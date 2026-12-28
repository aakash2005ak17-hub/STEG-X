
import io
import hashlib

from flask import Blueprint, request, send_file, jsonify
from werkzeug.utils import secure_filename

import core

bp = Blueprint("main", __name__)


@bp.get("/api/health")
def health():
    return jsonify({
        "status": "online",
        "application": "STEG-X",
        "version": "1.0"
    }), 200


@bp.post("/api/hide")
def hide():
    try:
        uploaded = request.files.get("file")
        if not uploaded:
            return jsonify({"error": "No file uploaded"}), 400

        kind = request.form.get("kind", "image").lower()
        payload = request.form.get("payload", "")
        message = request.form.get("message", "")

        data = uploaded.read()
        if not data:
            return jsonify({"error": "Uploaded file is empty"}), 400

        filename = secure_filename(uploaded.filename or "stegx_file")
        source = io.BytesIO(data)

        if kind == "image":
            result = core.image_encode(source, payload or message)
            output_name = "stegx_encoded.png"

        elif kind == "audio":
            result = core.wav_encode(source, payload or message)
            output_name = "stegx_encoded.wav"

        elif kind == "video":
            result = core.video_encode(source, payload or message)
            output_name = "stegx_encoded.mkv"

        elif kind == "document":
            result = core.pdf_encode(source, payload or message)
            output_name = "stegx_encoded.pdf"

        elif kind == "text":
            text = data.decode("utf-8")
            result = core.text_encode(text, payload or message)
            output_name = "stegx_encoded.txt"

        elif kind == "network":
            result = core.pcap_encode(source, payload or message)
            output_name = "stegx_encoded.pcap"

        else:
            return jsonify({"error": "Unsupported file type"}), 400

        return send_file(
            io.BytesIO(result),
            as_attachment=True,
            download_name=output_name,
            mimetype="application/octet-stream"
        )

    except Exception as error:
        return jsonify({"error": str(error)}), 400


@bp.post("/api/extract")
def extract():
    try:
        uploaded = request.files.get("file")
        if not uploaded:
            return jsonify({"error": "No file uploaded"}), 400

        kind = request.form.get("kind", "image").lower()
        data = uploaded.read()

        if kind == "image":
            result = core.image_decode(io.BytesIO(data))

        elif kind == "audio":
            result = core.wav_decode(io.BytesIO(data))

        elif kind == "video":
            result = core.video_decode(io.BytesIO(data))

        elif kind == "document":
            result = core.pdf_decode(io.BytesIO(data))

        elif kind == "text":
            result = core.text_decode(data.decode("utf-8"))

        elif kind == "network":
            result = core.pcap_decode(io.BytesIO(data))

        else:
            return jsonify({"error": "Unsupported file type"}), 400

        if isinstance(result, bytes):
            result = result.decode("utf-8", errors="replace")

        return jsonify({
            "success": True,
            "extracted_message": str(result)
        }), 200

    except Exception as error:
        return jsonify({"error": str(error)}), 400


@bp.post("/api/analyze")
def analyze():
    try:
        uploaded = request.files.get("file")
        if not uploaded:
            return jsonify({"error": "No file uploaded"}), 400

        data = uploaded.read()
        if not data:
            return jsonify({"error": "Uploaded file is empty"}), 400

        result = core.analyze(io.BytesIO(data))

        if not isinstance(result, dict):
            result = {"analysis": str(result)}

        result["sha256"] = hashlib.sha256(data).hexdigest()
        result["filename"] = secure_filename(uploaded.filename or "uploaded_file")
        result["file_size"] = len(data)

        return jsonify({
            "success": True,
            "report": result
        }), 200

    except Exception as error:
        return jsonify({"error": str(error)}), 400
