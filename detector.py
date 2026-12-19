"""Optional, offline AI-image score. No download or remote code at import or inference."""

import hashlib
import math
import os
from pathlib import Path
import threading

MODEL = "Deckard618/imdet · PE-Core Tiny (pe_tiny)"
REVISION = "17e493fd263f9195999d01dde1eee78ea8956638"
WEIGHT_SHA256 = "87cf796d2ca7cd20039e17c4be40ff4559f58d16d29410e38e3fb8234e60c10e"
WEIGHT_BYTES = 12_509_961
SECOND_MODEL = "onnx-community/ai-image-detection-ONNX · CapCheck ViT-B/16"
SECOND_REVISION = "e3cfe99f2841930a040a6281682c10c989965603"
SECOND_SHA256 = "11a8189f453b9bd7f3bbb6527f8aa5a116e6b6559ca933951ed434abf6ac8d95"
SECOND_BYTES = 87_333_629
_LOCK = threading.Lock()
_CACHE = {}


class _Unavailable(Exception):
    pass


def _session(second=False):
    """Cache only the verified ONNX graph. Invalid or unavailable files never get a score."""
    directory = os.environ.get("YZ_MODEL_DIR")
    if not directory:
        raise _Unavailable("本机未配置可选鉴别模型，未评分。")
    root = Path(directory).expanduser().resolve()
    if second:
        path = root / "second" / "model_quantized.onnx"
        size, checksum, input_name = SECOND_BYTES, SECOND_SHA256, "pixel_values"
    else:
        path = root / "model.onnx"
        size, checksum, input_name = WEIGHT_BYTES, WEIGHT_SHA256, "image"
    with _LOCK:
        try:
            stat = path.stat()
        except OSError as exc:
            raise _Unavailable("找不到鉴别权重，请按说明准备本机模型。") from exc
        key = (path, stat.st_ino, stat.st_mtime_ns, stat.st_size)
        if second in _CACHE and _CACHE[second][0] == key:
            return _CACHE[second][1]
        if stat.st_size != size:
            raise _Unavailable("鉴别权重大小不符，未加载。")
        graph = path.read_bytes()
        if hashlib.sha256(graph).hexdigest() != checksum:
            raise _Unavailable("鉴别权重校验不符，未加载。")
        try:
            import onnxruntime as ort
            import numpy as np
            from PIL import Image
        except (ImportError, OSError) as exc:
            raise _Unavailable("请在当前 Python 环境准备 ONNX Runtime、NumPy 与 Pillow。") from exc
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 2
        opts.inter_op_num_threads = 1
        session = ort.InferenceSession(graph, sess_options=opts, providers=["CPUExecutionProvider"])
        if (
            session.get_inputs()[0].name != input_name
            or session.get_outputs()[0].name != "logits"
            or session.get_providers() != ["CPUExecutionProvider"]
        ):
            raise _Unavailable("本机推理会话与指定 CPU 模型不匹配。")
        _CACHE[second] = (key, (session, np, Image))
        return _CACHE[second][1]


def _preprocess(path, np, Image, second=False):
    # Reproduce the author's Resize(256), CenterCrop(256), ToTensor pipeline.
    # Fixed RGB source pixels. Neither filenames, OCR nor metadata enter the model.
    with Image.open(path, formats=["PNG", "JPEG"]) as source:
        w, h = source.size
        short, long = min(w, h), max(w, h)
        if not short or w * h > 42_000_000 or long > 16_000 or long > short * 32:
            raise ValueError("Image dimensions outside inference limits")
        if getattr(source, "n_frames", 1) != 1:
            raise ValueError("Expected a single frame")
        if second:
            # Pinned ViTFeatureExtractor. Entire frame, RGB, bilinear resize,
            # rescale by 1/255, then mean=.5 and std=.5 for every channel.
            image = source.convert("RGB").resize((224, 224), Image.Resampling.BILINEAR)
            data = np.asarray(image, dtype=np.float32) / np.float32(255)
            data = (data - np.float32(0.5)) / np.float32(0.5)
            return np.ascontiguousarray(data.transpose(2, 0, 1)[None])
        size = (w * 256 // short, h * 256 // short)
        scaled = source.convert("RGB").resize(size, Image.Resampling.BILINEAR)
    left, top = (round((n - 256) / 2) for n in size)
    center = scaled.crop((left, top, left + 256, top + 256))
    rgb = np.asarray(center, dtype=np.float32) / np.float32(255)
    return np.ascontiguousarray(rgb.transpose(2, 0, 1)[None])


def _fake_score(logits):
    # The pinned classifier's labels are [fake, real]. Stable two-class softmax.
    if len(logits) != 2 or not all(math.isfinite(x) for x in logits):
        raise ValueError("Unexpected classifier output")
    peak = max(logits)
    fake, real = (math.exp(float(x) - float(peak)) for x in logits)
    return fake / (fake + real)


def _one(path, second):
    base = dict(
        model=SECOND_MODEL if second else MODEL, revision=SECOND_REVISION if second else REVISION
    )
    try:
        session, np, Image = _session(second)
        tensor = _preprocess(path, np, Image, second)
        logits = session.run(["logits"], {"pixel_values" if second else "image": tensor})[0][0]
        # PE-Core outputs [fake, real], CapCheck outputs [real, fake].
        score = _fake_score(logits[::-1] if second else logits)
    except _Unavailable as exc:
        return dict(base, state="unavailable", score=None, message=str(exc))
    except Exception:
        # A corrupt image or runtime error must not break the other independent checks.
        return dict(
            base, state="error", score=None, message="本次本机鉴别失败，请核对图片和模型环境。"
        )
    return dict(
        base,
        state="scored",
        score=score,
        message=(
            "全图缩放后评分，训练集为 CIFAKE。新生成器、设计稿和压缩图片可能误判。"
            if second
            else "本机模型对中心裁切区域的生成类评分。可能误判，请结合原始文件与制作记录核对。"
        ),
    )


def detect(path):
    """Two independent models. Keep both raw scores and never average conflicting results."""
    first = _one(path, False)
    second = _one(path, True)
    first["second"] = second
    first["conflict"] = None
    if first["state"] == "scored" and second["state"] == "scored":
        a, b = first["score"], second["score"]
        first["conflict"] = (a >= 0.5) != (b >= 0.5)
        if first["conflict"]:
            first["message"] = "两项评分倾向不同，请人工核对原件和创作记录。"
    return first
