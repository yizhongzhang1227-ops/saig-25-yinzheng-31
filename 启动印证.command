#!/bin/zsh
set -eu
cd "$(dirname "$0")"
base="${YZ_RUNTIME:-$HOME/Library/Application Support/SAIG-Yinzheng/runtime-3.0}"
if [[ ! -x "$base/env/bin/python" ]]; then
  echo '首次使用请先双击「准备印证组件.command」，成功后再启动。'; exit 1
fi
exec "$base/env/bin/python" -B server.py --open --port 0
