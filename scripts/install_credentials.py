"""在项目外准备 C2PA 依赖与固定信任快照。仅 --download 可联网，绝不读取作品。"""
import argparse
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from credentials import (CORE_VERSION, MAX_PEM, SDK_VERSION, TRUST_SHA256, TRUST_URL,
                         validated_roots)


def _check_sdk(lib):
    command = (
        "from pathlib import Path; import sys; "
        "lib = Path(sys.argv[1]).resolve(); sys.path.insert(0, str(lib)); "
        "import c2pa; "
        "sys.exit(0 if lib in Path(c2pa.__file__).resolve().parents and "
        "c2pa.__version__ == sys.argv[2] and c2pa.sdk_version() == sys.argv[3] else 2)"
    )
    subprocess.run([sys.executable, "-I", "-B", "-c", command, str(lib), SDK_VERSION, CORE_VERSION],
                   check=True, timeout=60)


def _download_pem():
    with urlopen(TRUST_URL, timeout=35) as response:
        if response.status != 200 or response.geturl() != TRUST_URL:
            raise ValueError("官方信任文件下载地址或响应异常")
        content = response.read(MAX_PEM + 1)
    validated_roots(content)
    return content


def prepare(target, download=False):
    if sys.version_info < (3, 10):
        raise ValueError("内容凭证组件需 Python 3.10 或以上，建议使用 3.12。")
    target = Path(target).expanduser().resolve()
    if target == ROOT or ROOT in target.parents:
        raise ValueError("请使用项目目录外的独立文件夹。")
    lib, pem = target / "lib", target / "c2pa-trust-list.pem"
    if not download and not (lib.is_dir() and pem.is_file()):
        raise ValueError("未找到完整组件，首次准备请指定 --download。")
    if pem.exists():
        with pem.open("rb") as f:
            validated_roots(f.read(MAX_PEM + 1))
    if download:
        target.mkdir(mode=0o700, parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=target) as area:
            temp = Path(area)
            if not pem.exists():
                payload = _download_pem()
                (temp / "roots").write_bytes(payload)
                os.link(temp / "roots", pem)
            if not lib.exists():
                stage = temp / "lib"
                subprocess.run(
                    [sys.executable, "-I", "-B", "-m", "pip", "--isolated",
                     "--disable-pip-version-check", "--no-cache-dir", "install",
                     "--index-url", "https://pypi.org/simple", "--only-binary=:all:",
                     "--target", str(stage), f"c2pa-python=={SDK_VERSION}"],
                    check=True, timeout=300,
                )
                _check_sdk(stage)
                if lib.exists():
                    raise ValueError("目标已存在。请选择新的独立目录。")
                stage.rename(lib)
    _check_sdk(lib)
    print(f"已核验 c2pa-python {SDK_VERSION}，c2pa-rs {CORE_VERSION}")
    print("C2PA 签名列表 SHA-256", TRUST_SHA256)
    print("export PYTHONPATH=" + shlex.quote(str(lib)) + '${PYTHONPATH:+:"$PYTHONPATH"}')
    print("export YZ_C2PA_ROOTS=" + shlex.quote(str(pem)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="检查本机 C2PA 组件及官方信任列表")
    parser.add_argument("--target", "--dest", required=True, help="项目外的 C2PA 独立目录")
    parser.add_argument("--download", action="store_true", help="从 PyPI 和官方信任列表仓库下载缺失项")
    args = parser.parse_args()
    try:
        prepare(args.target, args.download)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        parser.exit(1, f"未完成准备，请核对网络、Python 版本并使用独立目录。{exc}\n")
