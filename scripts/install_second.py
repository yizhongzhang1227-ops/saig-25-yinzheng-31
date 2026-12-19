"""Offline verification by default. Explicit --download fetches only fixed data files."""

import argparse
import hashlib
import os
from pathlib import Path
import sys
import tempfile
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from detector import SECOND_REVISION, SECOND_BYTES, SECOND_SHA256  # noqa: E402

ORIGIN = f"https://huggingface.co/onnx-community/ai-image-detection-ONNX/resolve/{SECOND_REVISION}"
FILES = (
    ("README.md", 4869, "18b0435e8b9ad40303ef08dcdc79acec99e81c2f0784c4b81269870a3ac66eec"),
    ("config.json", 828, "92944c46d329586c42349d9b2295416bc5fb23fb7ec6821f00707f0799c9cf19"),
    (
        "preprocessor_config.json",
        353,
        "ae9bb157b9629887cc74913a4e7c12c9308f374f0930e8072320e8f2e1583c5e",
    ),
    ("onnx/model_quantized.onnx", SECOND_BYTES, SECOND_SHA256),
)


def _check_or_copy(stream, size, expected, out=None):
    remaining = size
    digest = hashlib.sha256()
    while remaining:
        block = stream.read(min(remaining, 1024 * 1024))
        if not block:
            break
        remaining -= len(block)
        digest.update(block)
        if out is not None:
            out.write(block)
    if remaining or stream.read(1) or digest.hexdigest() != expected:
        raise ValueError("模型文件大小或 SHA-256 不符。请核对来源，已有文件不会被覆盖。")


def prepare(directory, download=False):
    directory = Path(directory).expanduser().resolve()
    target = (directory / "second").resolve()
    if target.parent != directory or target == ROOT or ROOT in target.parents:
        raise ValueError("模型应保存在项目外的独立目录。")
    if download:
        target.mkdir(mode=0o700, parents=True, exist_ok=True)
    for relative, size, digest in FILES:
        path = target / Path(relative).name
        if path.exists():
            with path.open("rb") as stream:
                _check_or_copy(stream, size, digest)
        elif download:
            with tempfile.TemporaryDirectory(dir=target) as staging:
                tmp = Path(staging) / path.name
                with urlopen(f"{ORIGIN}/{relative}", timeout=120) as stream, tmp.open("xb") as dest:
                    _check_or_copy(stream, size, digest, dest)
                os.link(tmp, path)
        else:
            raise ValueError(f"缺少 second/{path.name}，如需联网下载请显式加 --download。")
        print("second/" + path.name, "SHA-256", digest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="准备或核验独立 ViT 鉴别模型")
    parser.add_argument(
        "--target",
        "--model-dir",
        default=os.getenv("YZ_MODEL_DIR"),
        help="与第一模型相同的根目录，自动使用 second 子目录。",
    )
    parser.add_argument("--download", action="store_true", help="仅缺失文件会从指定上游版本下载。")
    args = parser.parse_args()
    if not args.target:
        parser.error("请指定 --target 或 YZ_MODEL_DIR。")
    try:
        prepare(args.target, args.download)
    except (ValueError, OSError) as exc:
        parser.exit(1, f"准备失败，{exc}\n")
