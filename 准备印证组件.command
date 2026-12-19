#!/bin/zsh
set -eu
umask 077
cd "$(dirname "$0")"
base="${YZ_RUNTIME:-$HOME/Library/Application Support/SAIG-Yinzheng/runtime-3.0}"
if command -v python3.12 >/dev/null; then
  py=$(command -v python3.12)
elif [[ -x "$HOME/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python" ]]; then
  py="$HOME/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python"
else
  echo '请先安装 Python 3.12 和 Xcode 命令行工具。'; exit 1
fi
echo '准备本机推理、签名验证和官方信任列表。首次安装需要下载公开依赖，不会发送作品。'
mkdir -p "$base"
[[ -x "$base/env/bin/python" ]] || "$py" -m venv "$base/env"
envpy="$base/env/bin/python"
"$envpy" -I -B -m pip install --isolated --only-binary=:all: --disable-pip-version-check -r requirements.txt
"$envpy" -B scripts/install_detector.py --target "$base/weights" --download
"$envpy" -B scripts/install_second.py --target "$base/weights" --download
"$envpy" -B scripts/install_credentials.py --target "$base/cert" --download
echo '已准备好，请双击「启动印证.command」。'
