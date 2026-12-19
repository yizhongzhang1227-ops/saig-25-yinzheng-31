"""受限的静态 WebP、HEIC、HEIF 读取。预览仅用于屏幕显示，绝不替代或覆盖原件。"""
import base64
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import tempfile
import threading


_LOCK = threading.Lock()
_ENCODINGS = (b"heic", b"heix", b"heim", b"heis")
_UNSUPPORTED = (b"avif", b"avis", b"hevc", b"hevx", b"hevm", b"hevs", b"msf1")
_LIMIT = 20 * 1024 * 1024
PREVIEW_TAG = b"YZ-INSPECTION-PREVIEW"
READ_ONLY = frozenset(("webp", "heic", "heif"))


def identify(data):
    """仅按文件头分流。实际接受前还需校验容器和解码主图。"""
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    if data[4:8] != b"ftyp" or len(data) < 16:
        return ""
    end = int.from_bytes(data[:4], "big")
    if not 16 <= end <= min(4096, len(data)) or end % 4:
        return ""
    brands = [data[8:12]] + [data[i:i+4] for i in range(16, end, 4)]
    if any(code in _UNSUPPORTED for code in brands):
        return ""
    if brands[0] in _ENCODINGS:
        return "heic"
    if brands[0] in (b"mif1", b"mif2", b"heif") or any(x in _ENCODINGS for x in brands):
        return "heif"
    return ""


def unsupported(data):
    if data[4:8] == b"ftyp":
        return "不支持此容器、动态 HEIF 或 AVIF，未检查标识"
    return "仅检查 PNG、JPEG 及可解码的静态 WebP、HEIC、HEIF 原件"


def prepare():
    if platform.system() != "Darwin":
        raise ValueError("WebP、HEIC 和 HEIF 检查需 macOS ImageIO，本机未检查")
    source = Path(__file__).resolve().with_suffix(".swift")
    cache = Path(os.getenv("YINZHENG_FORMAT_CACHE") or
                 Path.home() / "Library/Caches/SAIG-Yinzheng").expanduser()
    with _LOCK:
        try:
            tag = hashlib.sha256(source.read_bytes() + platform.platform().encode()).hexdigest()[:16]
            cache.mkdir(mode=0o700, parents=True, exist_ok=True)
            binary = cache.resolve() / ("formats-" + tag)
            if binary.is_file() and os.access(binary, os.X_OK):
                return binary
            with tempfile.TemporaryDirectory(dir=cache) as tmp:
                candidate = Path(tmp) / "formats"
                subprocess.run(["/usr/bin/xcrun", "swiftc", "-O", str(source), "-o", str(candidate)],
                               timeout=120, check=True, capture_output=True)
                candidate.replace(binary)
            return binary
        except (OSError, subprocess.SubprocessError) as exc:
            raise ValueError("无法准备本地预览组件，请检查 Xcode Command Line Tools") from exc


def _webp_parts(data):
    if int.from_bytes(data[4:8], "little") + 8 != len(data):
        raise ValueError("WebP 文件长度不符")
    offset, images, count = 12, 0, 0
    while offset < len(data):
        count += 1
        if count > 16384 or offset + 8 > len(data):
            raise ValueError("WebP 区块不完整")
        tag = data[offset:offset + 4]
        size = int.from_bytes(data[offset+4:offset+8], "little")
        offset += 8
        end = offset + size
        if end + size % 2 > len(data):
            raise ValueError("WebP 区块长度异常")
        if tag in (b"ANIM", b"ANMF") or (tag == b"VP8X" and size and data[offset] & 2):
            raise ValueError("暂不支持动态 WebP，未检查标识")
        if tag in (b"VP8 ", b"VP8L"):
            images += 1
        if tag in (b"XMP ", b"EXIF", b"C2PA"):
            yield tag, data[offset:end]
        offset = end + size % 2
    if images != 1:
        raise ValueError("仅支持有效的单帧 WebP")


def _heif_check(data):
    pos, count = 0, 0
    while pos < len(data):
        count += 1
        if pos + 8 > len(data) or count > 16384:
            raise ValueError("HEIF 容器不完整")
        size = int.from_bytes(data[pos:pos+4], "big")
        if size == 1:
            size = int.from_bytes(data[pos+8:pos+16], "big")
            if size < 16:
                raise ValueError("HEIF 扩展区块无效")
        elif not size:
            size = len(data) - pos
        if size < 8 or pos + size > len(data):
            raise ValueError("HEIF 文件长度异常")
        if data[pos+4:pos+8] == b"moov":
            raise ValueError("多帧 HEIF 或视频轨道未检查，请使用单张原件")
        pos += size


def _run(data, mode):
    kind = identify(data)
    if kind not in READ_ONLY or len(data) > _LIMIT:
        raise ValueError("检查预览仅限 20 MiB 内的静态 WebP、HEIC、HEIF")
    if kind == "webp":
        for _ in _webp_parts(data):
            pass
    else:
        _heif_check(data)
    try:
        r = subprocess.run([str(prepare()), mode], input=data, capture_output=True, timeout=40)
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError("图像读取失败或超时，尚未完成检查") from exc
    if r.returncode:
        reason = r.stderr.decode("utf-8", "replace").splitlines()
        raise ValueError(next((s[3:120] for s in reason if s.startswith("YZ:")), "本机解码失败，未检查标识"))
    return r.stdout


def probe(data):
    info = json.loads(_run(data, "info"))
    blocks = []
    if identify(data) == "webp":
        size = 0
        for tag, payload in _webp_parts(data):
            size += len(payload)
            if len(blocks) >= 32 or size > 4 * 1024 * 1024:
                info["limited"] = True
                break
            blocks.append((tag, payload))
    else:
        if info.get("xmp"):
            blocks.append((b"XMP ", base64.b64decode(info["xmp"], validate=True)))
        if info.get("comment"):
            blocks.append((b"TEXT", info["comment"]))
        if b"c2pa" in data:
            blocks.append((b"C2PA", b""))
    return info, blocks


def preview(data: bytes) -> bytes:
    """生成检查用 JPEG，仅支持三种只读格式。不返回写路径或可复用的标识副本。"""
    jpg = _run(data, "preview")
    if not (jpg.startswith(b"\xff\xd8") and jpg.endswith(b"\xff\xd9") and PREVIEW_TAG in jpg[:65536]):
        raise ValueError("预览缺少检查标记，已停止输出")
    # 原件摘要只用于关联，不签署文件或移植第三方声明。
    notice = PREVIEW_TAG + b" ONLY / ORIGINAL SHA-256 " + hashlib.sha256(data).hexdigest().encode()
    return jpg[:2] + b"\xff\xfe" + (len(notice) + 2).to_bytes(2, "big") + notice + jpg[2:]
