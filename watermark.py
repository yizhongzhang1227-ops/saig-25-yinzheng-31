"""Read-only check of the two documented dwtDct payloads. No model, encoder, or network.

The string dwtDct is the method name used by invisible-watermark. Its default
maxDct path reads a Haar approximation band. It does not call a DCT for this
particular mode. See docs/隐形水印.md for source code references and limitations.
"""
from pathlib import Path


SCHEME = "invisible-watermark · dwtDct"
# Fixed public signals. A match identifies a payload, never the author.
_SIGNALS = (
    ("StableDiffusionV1", b"StableDiffusionV1"),
    ("SDXL", bytes.fromhex("B3EC907BB19E")),
)
_SCOPE = "只检查 SD V1 / SDXL 的两种公开固定水印，不含 SynthID。"
_MAX_PIXELS = 40_000_000


def _result(state, message, marker="", bits=0):
    return {
        "state": state,
        "scheme": SCHEME,
        "marker": marker,
        "bits": bits,
        "message": message,
        "scope": _SCOPE,
    }


def _block_votes(image, np):
    """One bit per full 8x8 region in file order. Bound working memory by strip."""
    width = image.width // 8 * 8
    height = image.height // 8 * 8
    rows_per_strip = max(8, (512 * 1024 // width) // 8 * 8)
    votes = np.empty((height // 8, width // 8), dtype=np.bool_)
    for top in range(0, height, rows_per_strip):
        bottom = min(top + rows_per_strip, height)
        strip = image.crop((0, top, width, bottom)).convert("RGB")
        rgb = np.asarray(strip, dtype=np.int32)
        # Match the 8-bit, full-range OpenCV RGB -> YUV rounding convention.
        r, g, b = rgb.transpose(2, 0, 1)
        y = (4899 * r + 9617 * g + 1868 * b + 8192) >> 14
        u = (((b - y) * 8061 + 8192) >> 14) + 128
        # Twice the Haar LL coefficient is exactly the sum of a 2 x 2 cell.
        ll2 = u[::2, ::2] + u[::2, 1::2] + u[1::2, ::2] + u[1::2, 1::2]
        cells = ll2.reshape((bottom - top) // 8, 4, width // 8, 4)
        # Maximum over a 4 x 4 block except the first coefficient.
        peak = np.maximum(cells[:, 0, :, 1:].max(axis=2), cells[:, 1:].max(axis=(1, 3)))
        votes[top // 8 : bottom // 8] = peak % 72 > 36
    return votes.ravel()


def _matches(votes, encoded, np):
    """Apply the published vote rule, then require a complete exact match."""
    length = len(encoded) * 8
    rounds, tail = divmod(votes.size, length)
    if not rounds:
        return False
    complete = votes[: rounds * length].reshape(rounds, length)
    count = complete.sum(axis=0, dtype=np.int64)
    total = np.full(length, rounds, dtype=np.int64)
    if tail:
        count[:tail] += votes[-tail:]
        total[:tail] += 1
    decoded = np.packbits(count * 255 > total * 127)
    return decoded.tobytes() == encoded


def detect(path):
    """Inspect one local PNG or JPEG without writing it or sending it elsewhere."""
    try:
        import numpy as np
        from PIL import Image
    except (ImportError, OSError):
        return _result("unavailable", "尚未检测。请在本机 Python 环境安装 NumPy 和 Pillow。")
    try:
        with Image.open(Path(path), formats=("PNG", "JPEG")) as image:
            area = image.width * image.height
            if image.width > 32768 or image.height > 32768 or area > _MAX_PIXELS:
                return _result("unavailable", "图片超出本机水印检测尺寸上限，未作判断。")
            if area < 256 * 256 or min(image.size) < 8:
                return _result("unavailable", "图片尺寸不足，无法核对这两种固定水印。")
            if getattr(image, "is_animated", False):
                return _result("unavailable", "本机水印检测仅支持单帧 PNG 和 JPEG。")
            votes = _block_votes(image, np)
        for marker, payload in _SIGNALS:
            if _matches(votes, payload, np):
                return _result(
                    "detected",
                    f"读到 {marker} 公开固定水印。仅说明信号吻合，不能证明生成工具、作者或授权。",
                    marker,
                    len(payload) * 8,
                )
        return _result(
            "not_detected",
            "未检出 SD V1 或 SDXL 公开固定水印。未检查 SynthID，无法排除 AI 生成或编辑。",
        )
    except (Image.DecompressionBombError, MemoryError):
        return _result("unavailable", "图片过大，未作水印判断。")
    except (OSError, ValueError, TypeError, SyntaxError, OverflowError, EOFError):
        return _result("error", "文件不可读或格式异常，水印检测失败。")


if __name__ == "__main__":
    import argparse
    import json

    parser = argparse.ArgumentParser(description="离线只读核对 SD V1 和 SDXL 固定水印")
    parser.add_argument("files", nargs="+", type=Path, metavar="IMAGE")
    args = parser.parse_args()
    failed = False
    for item in args.files:
        result = detect(item)
        print(json.dumps({"file": item.name, **result}, ensure_ascii=False))
        if result["state"] in ("error", "unavailable"):
            failed = True
    raise SystemExit(1 if failed else 0)
