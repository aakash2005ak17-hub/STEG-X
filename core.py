
import io
import os
import re
import struct
import hashlib
import zlib
import tempfile

import numpy as np
from PIL import Image


# ============================================================
# STEG-X CORE ENGINE
# ============================================================

MARK = b"\nSTEGX_PAYLOAD_V1:"
TEXT_MARK = "\u2063\u2064"

IMAGE_MAGIC = b"STGXQIM2"
IMAGE_VERSION = 2
BLOCK = 8
DELTA = 48.0
REPEAT = 3

COEFF_A = (2, 3)
COEFF_B = (3, 2)


# ============================================================
# GENERAL PAYLOAD UTILITIES
# ============================================================

def pack(data: bytes) -> bytes:
    if not isinstance(data, bytes):
        raise TypeError("Payload must be bytes.")

    return MARK + str(len(data)).encode() + b":" + data


def unpack(blob: bytes) -> bytes:
    i = blob.rfind(MARK)

    if i < 0:
        raise ValueError("No STEG-X payload marker found.")

    tail = blob[i + len(MARK):]
    n, sep, payload = tail.partition(b":")

    if not sep or not n.isdigit():
        raise ValueError("Invalid payload marker.")

    size = int(n)

    if len(payload) < size:
        raise ValueError("Payload is truncated.")

    return payload[:size]


def bits(data: bytes) -> np.ndarray:
    return np.unpackbits(np.frombuffer(data, dtype=np.uint8))


def unbits(arr) -> bytes:
    arr = np.asarray(arr, dtype=np.uint8)
    arr = arr[:len(arr) // 8 * 8]

    if len(arr) == 0:
        return b""

    return np.packbits(arr).tobytes()


# ============================================================
# IMAGE DCT QIM ENGINE
# ============================================================

def _image_load(raw: bytes):
    try:
        image = Image.open(io.BytesIO(raw))
        image.load()

        fmt = image.format

        if fmt not in ("PNG", "JPEG"):
            raise ValueError("Only PNG and JPEG carrier images are supported.")

        return np.asarray(image.convert("RGB"), dtype=np.uint8), fmt

    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("Invalid image file.") from exc


def _qim_encode(value: float, bit: int) -> float:
    center = int(round(value / DELTA))

    candidates = [
        k for k in range(center - 4, center + 5)
        if (k & 1) == bit
    ]

    selected = min(
        candidates,
        key=lambda k: abs(k * DELTA - value)
    )

    return selected * DELTA


def _qim_decode(value: float) -> int:
    return int(round(value / DELTA)) & 1


def _image_payload(data: bytes) -> bytes:
    if not isinstance(data, bytes):
        raise TypeError("Image payload must be bytes.")

    checksum = zlib.crc32(data) & 0xFFFFFFFF
    digest = hashlib.sha256(data).digest()

    return (
        IMAGE_MAGIC
        + struct.pack(">I", len(data))
        + struct.pack(">I", checksum)
        + digest
        + data
    )


def _image_payload_read(data: bytes) -> bytes:
    header_size = 8 + 4 + 4 + 32

    if len(data) < header_size:
        raise ValueError("Incomplete STEG-X image payload.")

    if data[:8] != IMAGE_MAGIC:
        raise ValueError("STEG-X image marker not found.")

    length = struct.unpack(">I", data[8:12])[0]
    expected_crc = struct.unpack(">I", data[12:16])[0]
    expected_hash = data[16:48]

    if length > len(data) - header_size:
        raise ValueError("Payload is truncated.")

    payload = data[48:48 + length]

    actual_crc = zlib.crc32(payload) & 0xFFFFFFFF
    actual_hash = hashlib.sha256(payload).digest()

    if actual_crc != expected_crc:
        raise ValueError("Payload CRC verification failed.")

    if actual_hash != expected_hash:
        raise ValueError("Payload SHA-256 verification failed.")

    return payload


def _image_bits_encode(data: bytes):
    original = bits(data)

    # Simple repetition coding.
    return np.repeat(original, REPEAT)


def _image_bits_decode(data: np.ndarray):
    usable = len(data) // REPEAT * REPEAT

    if usable == 0:
        return np.array([], dtype=np.uint8)

    groups = data[:usable].reshape(-1, REPEAT)

    return (groups.sum(axis=1) >= 2).astype(np.uint8)


def image_encode(raw: bytes, message) -> bytes:
    """
    Embed a binary payload or UTF-8 string in PNG/JPEG.
    Uses block DCT coefficient-difference QIM.
    """

    if isinstance(message, str):
        message = message.encode("utf-8")

    if not isinstance(message, bytes):
        raise TypeError("Payload must be bytes or string.")

    rgb, fmt = _image_load(raw)

    height, width = rgb.shape[:2]
    blocks_x = width // BLOCK
    blocks_y = height // BLOCK
    capacity = blocks_x * blocks_y

    payload = _image_payload(message)
    encoded_bits = _image_bits_encode(payload)

    if len(encoded_bits) > capacity:
        raise ValueError(
            "Payload too large for this image. "
            f"Required blocks: {len(encoded_bits)}; "
            f"available blocks: {capacity}."
        )

    try:
        import cv2
    except ImportError as exc:
        raise RuntimeError("Install opencv-python-headless.") from exc

    ycrcb = cv2.cvtColor(rgb, cv2.COLOR_RGB2YCrCb)
    y_channel = ycrcb[:, :, 0].astype(np.float32)

    position = 0

    for by in range(blocks_y):
        for bx in range(blocks_x):

            if position >= len(encoded_bits):
                break

            y = by * BLOCK
            x = bx * BLOCK

            block = y_channel[y:y + BLOCK, x:x + BLOCK]
            dct = cv2.dct(block)

            a = COEFF_A
            b = COEFF_B

            difference = float(dct[a] - dct[b])

            target = _qim_encode(
                difference,
                int(encoded_bits[position])
            )

            adjustment = (target - difference) / 2.0

            dct[a] += adjustment
            dct[b] -= adjustment

            y_channel[y:y + BLOCK, x:x + BLOCK] = cv2.idct(dct)

            position += 1

        if position >= len(encoded_bits):
            break

    ycrcb[:, :, 0] = np.clip(
        y_channel, 0, 255
    ).astype(np.uint8)

    result = cv2.cvtColor(ycrcb, cv2.COLOR_YCrCb2RGB)

    output = io.BytesIO()

    if fmt == "PNG":
        Image.fromarray(result).save(
            output,
            format="PNG",
            optimize=False
        )
    else:
        Image.fromarray(result).save(
            output,
            format="JPEG",
            quality=100,
            subsampling=0
        )

    return output.getvalue()


def image_decode(raw: bytes) -> bytes:
    """
    Extract binary payload from a STEG-X DCT image.
    """

    try:
        import cv2
    except ImportError as exc:
        raise RuntimeError("Install opencv-python-headless.") from exc

    rgb, _ = _image_load(raw)

    height, width = rgb.shape[:2]
    blocks_x = width // BLOCK
    blocks_y = height // BLOCK

    ycrcb = cv2.cvtColor(rgb, cv2.COLOR_RGB2YCrCb)
    y_channel = ycrcb[:, :, 0].astype(np.float32)

    recovered = []

    header_bytes = 48
    required_bits = header_bytes * 8
    required_encoded_bits = required_bits * REPEAT

    for by in range(blocks_y):
        for bx in range(blocks_x):

            y = by * BLOCK
            x = bx * BLOCK

            block = y_channel[y:y + BLOCK, x:x + BLOCK]
            dct = cv2.dct(block)

            difference = float(
                dct[COEFF_A] - dct[COEFF_B]
            )

            recovered.append(_qim_decode(difference))

            if len(recovered) < required_encoded_bits:
                continue

            decoded = _image_bits_decode(
                np.asarray(recovered, dtype=np.uint8)
            )

            header = unbits(decoded[:header_bytes * 8])

            if header[:8] != IMAGE_MAGIC:
                raise ValueError(
                    "STEG-X marker not found or image was modified."
                )

            payload_length = struct.unpack(
                ">I", header[8:12]
            )[0]

            total_bytes = header_bytes + payload_length
            required_bits = total_bytes * 8
            required_encoded_bits = required_bits * REPEAT

            if len(recovered) >= required_encoded_bits:
                decoded = _image_bits_decode(
                    np.asarray(recovered[:required_encoded_bits],
                               dtype=np.uint8)
                )

                return _image_payload_read(unbits(decoded))

    raise ValueError("Payload missing, damaged, or truncated.")


# ============================================================
# WAV AUDIO
# ============================================================

def wav_encode(raw: bytes, message) -> bytes:
    import soundfile as sf

    if isinstance(message, str):
        message = message.encode("utf-8")

    audio, rate = sf.read(
        io.BytesIO(raw),
        dtype="int16",
        always_2d=True
    )

    payload = pack(message)
    payload_bits = bits(payload)

    flat = audio.reshape(-1)

    if len(payload_bits) > flat.size:
        raise ValueError("Message too large for this WAV file.")

    flat[:len(payload_bits)] = (
        flat[:len(payload_bits)] & np.int16(0xFFFE)
    ) | payload_bits.astype(np.int16)

    output = io.BytesIO()

    sf.write(
        output,
        audio,
        rate,
        format="WAV",
        subtype="PCM_16"
    )

    return output.getvalue()


def wav_decode(raw: bytes) -> bytes:
    import soundfile as sf

    audio, _ = sf.read(
        io.BytesIO(raw),
        dtype="int16",
        always_2d=True
    )

    return unpack(
        unbits(audio.reshape(-1) & 1)
    )


# ============================================================
# TEXT STEGANOGRAPHY
# ============================================================

def text_encode(raw: bytes, message) -> bytes:
    text = raw.decode("utf-8")

    if isinstance(message, str):
        message = message.encode("utf-8")

    payload = pack(message)
    encoded = "".join(f"{x:08b}" for x in payload)

    hidden = "".join(
        TEXT_MARK[0] if bit == "0" else TEXT_MARK[1]
        for bit in encoded
    )

    return (text + hidden).encode("utf-8")


def text_decode(raw: bytes) -> bytes:
    text = raw.decode("utf-8")

    hidden = [
        c for c in text
        if c == TEXT_MARK[0] or c == TEXT_MARK[1]
    ]

    if not hidden:
        raise ValueError("No invisible payload found.")

    bitstr = "".join(
        "0" if c == TEXT_MARK[0] else "1"
        for c in hidden
    )

    usable = len(bitstr) // 8 * 8

    data = bytes(
        int(bitstr[i:i + 8], 2)
        for i in range(0, usable, 8)
    )

    return unpack(data)


# ============================================================
# PDF APPEND METHOD
# ============================================================

def pdf_encode(raw: bytes, message) -> bytes:
    if not raw.startswith(b"%PDF-"):
        raise ValueError("Carrier must be a PDF.")

    if isinstance(message, str):
        message = message.encode("utf-8")

    return raw + pack(message)


def pdf_decode(raw: bytes) -> bytes:
    return unpack(raw)


# ============================================================
# VIDEO LSB METHOD
# ============================================================

def video_encode(raw: bytes, message) -> bytes:
    import cv2

    if isinstance(message, str):
        message = message.encode("utf-8")

    src = tempfile.NamedTemporaryFile(
        suffix=".mp4", delete=False
    )

    try:
        src.write(raw)
        src.close()

        cap = cv2.VideoCapture(src.name)

        if not cap.isOpened():
            raise ValueError("Could not read video.")

        fps = cap.get(cv2.CAP_PROP_FPS) or 24
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

        payload_bits = bits(pack(message))
        frames = []
        position = 0

        while True:
            ok, frame = cap.read()

            if not ok:
                break

            if position < len(payload_bits):
                flat = frame.reshape(-1)
                take = min(len(flat), len(payload_bits) - position)

                flat[:take] = (
                    (flat[:take] & 254)
                    | payload_bits[position:position + take]
                )

                position += take

            frames.append(frame)

        cap.release()

        if not frames:
            raise ValueError("Video contains no readable frames.")

        if position < len(payload_bits):
            raise ValueError("Payload too large for video.")

        outpath = tempfile.NamedTemporaryFile(
            suffix=".avi", delete=False
        ).name

        try:
            writer = cv2.VideoWriter(
                outpath,
                cv2.VideoWriter_fourcc(*"FFV1"),
                fps,
                (width, height)
            )

            for frame in frames:
                writer.write(frame)

            writer.release()

            with open(outpath, "rb") as file:
                return file.read()

        finally:
            if os.path.exists(outpath):
                os.unlink(outpath)

    finally:
        if os.path.exists(src.name):
            os.unlink(src.name)


def video_decode(raw: bytes) -> bytes:
    import cv2

    src = tempfile.NamedTemporaryFile(
        suffix=".avi", delete=False
    )

    try:
        src.write(raw)
        src.close()

        cap = cv2.VideoCapture(src.name)
        chunks = []

        while True:
            ok, frame = cap.read()

            if not ok:
                break

            chunks.append(frame.reshape(-1) & 1)

        cap.release()

        if not chunks:
            raise ValueError("Could not decode video.")

        return unpack(unbits(np.concatenate(chunks)))

    finally:
        if os.path.exists(src.name):
            os.unlink(src.name)


# ============================================================
# PCAP
# ============================================================

def pcap_encode(raw: bytes, message) -> bytes:
    from scapy.all import rdpcap, wrpcap, UDP, Raw

    if isinstance(message, str):
        message = message.encode("utf-8")

    packets = rdpcap(io.BytesIO(raw))
    payload = pack(message)

    for packet in packets:
        if UDP in packet:
            old = bytes(packet[UDP].payload)
            packet[UDP].remove_payload()
            packet[UDP].add_payload(Raw(old + payload))
            break
    else:
        raise ValueError("No UDP packet found.")

    output = io.BytesIO()
    wrpcap(output, packets)

    return output.getvalue()


def pcap_decode(raw: bytes) -> bytes:
    from scapy.all import rdpcap, UDP, Raw

    packets = rdpcap(io.BytesIO(raw))

    for packet in packets:
        if UDP in packet and Raw in packet:
            try:
                return unpack(bytes(packet[Raw]))
            except Exception:
                continue

    raise ValueError("No STEG-X payload found in UDP data.")


# ============================================================
# FORENSIC ANALYSIS
# ============================================================

def analyze(raw: bytes, filename: str) -> dict:
    sample = raw[:min(len(raw), 2_000_000)]

    if sample:
        counts = np.bincount(
            np.frombuffer(sample, dtype=np.uint8),
            minlength=256
        )

        probs = counts[counts > 0] / counts.sum()

        entropy = float(
            -(probs * np.log2(probs)).sum()
        )

        printable = sum(
            32 <= b < 127 or b in (9, 10, 13)
            for b in sample
        )

        printable_ratio = printable / len(sample)

    else:
        entropy = 0.0
        printable_ratio = 0.0

    return {
        "filename": filename,
        "size_bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "entropy_bits_per_byte": round(entropy, 4),
        "printable_ascii_ratio": round(printable_ratio, 4),
        "known_stegx_marker": (
            MARK in raw
            or IMAGE_MAGIC in raw
        ),
        "file_signature": raw[:16].hex(" "),
        "warning": (
            "Heuristic triage only. "
            "High entropy or unusual structure does not prove steganography."
        )
    }
