"""Verify a local model. Only --download enables network access."""

import argparse
import hashlib
import os
from pathlib import Path
import sys
import tempfile
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from detector import REVISION, WEIGHT_BYTES, WEIGHT_SHA256  # noqa: E402

ORIGIN = f"https://huggingface.co/Deckard618/imdet/resolve/{REVISION}"
FILES = (
    (
        "pe_tiny/LICENSE-pe_tiny.txt",
        11357,
        "c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4",
    ),
    ("NOTICE", 1038, "52acf07f669b3ff5c90ed728eeaba34b1b571ac601139d4d51671bdd2581ef22"),
    (
        "pe_tiny/config.json",
        657,
        "9facba71cf899c3a6335835a4a7d2b3644b9521f157be6de1de420c8087f568a",
    ),
    ("pe_tiny/model.onnx", WEIGHT_BYTES, WEIGHT_SHA256),
)


def prepare(directory, download=False):
    target = Path(directory).expanduser().resolve()
    if ROOT == target or ROOT in target.parents:
        raise ValueError("请将模型目录放在项目以外，避免将权重打入源码包。")
    if download:
        target.mkdir(mode=0o700, parents=True, exist_ok=True)
    for relative, size, digest in FILES:
        dest = target / Path(relative).name
        if dest.exists():
            if (
                dest.stat().st_size != size
                or hashlib.sha256(dest.read_bytes()).hexdigest() != digest
            ):
                raise ValueError(f"{dest.name} 校验不符，请改用新的空目录。原文件已保留。")
        else:
            if not download:
                raise ValueError(f"缺少 {dest.name}。需要下载时请显式加 --download。")
            with urlopen(ORIGIN + "/" + relative, timeout=90) as response:
                payload = response.read(size + 1)
            if len(payload) != size or hashlib.sha256(payload).hexdigest() != digest:
                raise ValueError(f"{dest.name} 下载内容校验失败，未安装。")
            with tempfile.TemporaryDirectory(dir=target) as staging:
                path = Path(staging) / dest.name
                path.write_bytes(payload)
                # Do not replace an existing file, even if another installer just finished.
                os.link(path, dest)
        print(dest.name, "SHA-256", digest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="校验或准备本机 PE-Core Tiny 模型与许可")
    parser.add_argument(
        "--target",
        "--model-dir",
        default=os.getenv("YZ_MODEL_DIR"),
        help="模型目录，也可设置 YZ_MODEL_DIR",
    )
    parser.add_argument(
        "--download", action="store_true", help="仅在文件缺失时访问固定的 Hugging Face 版本"
    )
    args = parser.parse_args()
    if not args.target:
        parser.error("请指定 --target 或 YZ_MODEL_DIR。")
    try:
        prepare(args.target, args.download)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"准备失败，{exc}\n")
