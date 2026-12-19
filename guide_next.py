"""Select one editorial next step without handling a work, its record or a raw question."""
from collections import deque
import json
import os
from pathlib import Path
import subprocess
import threading
import time
import urllib.request

MODEL = "deepseek-v4.1-flash-1214"
ENDPOINT = "https://llm.markyin.com/v1/chat/completions"
HOST = Path("/Applications/DeepSeek Harness.app/Contents/MacOS/DeepSeek Harness")
BRIDGE = Path.home() / "Library/Application Support/SAIG-Fanda/赛事通道.mjs"

# Each public action has a fixed local sentence. Model text never reaches the user.
ACTIONS = {
    "wait": "等本机检查结束，再逐项核对原图。",
    "retry": "先确认原图可以打开，再重新检查或手动核对。",
    "compare": "并排查看各项证据，遇到不一致时保留原件并请作者核实。",
    "checklist": "从审稿建议逐项核对，完成一项再处理下一项。",
    "measure": "在原图中定位标识，用字高尺量字，再按最终展示尺寸检查可读性。",
    "readback": "将副本重新导入，逐项比对写入前后的文件声明。",
    "records": "向素材提供方索取原始记录，逐项核对允许用途和期限。",
    "redact": "先用无图版预览，交接前人工检查记录中是否有不宜分享的内容。",
}
TOPICS = {
    "evidence": ("compare", "records"),
    "batch": ("checklist", "compare"),
    "next": ("checklist", "compare"),
    "rights": ("records", "checklist"),
    "file": ("readback", "compare"),
    "label": ("measure", "checklist"),
    "export": ("redact", "checklist"),
}
STAGES = {"ready", "pending", "error", "review"}
PROMPT = """请选择编辑首先要点击的操作。操作编号必须是下方候选行首的英文单词。topic 是预设问题类别，stage 是本机检查进度。
evidence 核验证据，batch 批量检查，next 下一步，rights 使用范围，file 文件声明，label 可见标识，export 交接。
pending 需等待，error 需重试，review 需人工核对，ready 已完成本机检查。
只从下列候选中选一个操作编号，不判断真伪、版权或合规，不补写任何证据。
仅输出 JSON 对象 {"next":"编号"}。"""
SLOTS = threading.BoundedSemaphore(2)
LOCK = threading.Lock()
CALLS = deque()


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise ValueError("不转发请求")


def route():
    if os.getenv("YZ_GUIDE_OFFLINE") == "1":
        return "local"
    if os.getenv("SAIG_API_KEY", "").strip():
        return "api"
    return "bridge" if HOST.is_file() and BRIDGE.is_file() else "local"


def complete(body, channel):
    raw = json.dumps(body, ensure_ascii=False).encode()
    if channel == "bridge":
        env = {k: os.environ[k] for k in ("HOME", "PATH", "TMPDIR", "LANG") if k in os.environ}
        result = subprocess.run(
            [str(HOST), str(BRIDGE)], input=raw, capture_output=True,
            env=dict(env, ELECTRON_RUN_AS_NODE="1"), timeout=18, check=True,
        )
        data = json.loads(result.stdout)
        if data.get("model") != MODEL:
            raise ValueError("模型不可用")
        return data["answer"]
    req = urllib.request.Request(ENDPOINT, raw, {
        "Content-Type": "application/json",
        "Authorization": "Bearer " + os.environ["SAIG_API_KEY"].strip(),
    })
    with urllib.request.build_opener(NoRedirect()).open(req, timeout=16) as response:
        data = json.loads(response.read(48000))
    if data.get("model") != MODEL:
        raise ValueError("模型不可用")
    choice = data["choices"][0]
    if choice.get("finish_reason") == "length":
        raise ValueError("回复不完整")
    return choice["message"]["content"]


def recommend(data):
    if not isinstance(data, dict) or set(data) != {"topic", "stage"}:
        raise ValueError("仅支持预设问题类别与检查进度")
    topic, stage = data["topic"], data["stage"]
    if (not isinstance(topic, str) or topic not in TOPICS
            or not isinstance(stage, str) or stage not in STAGES):
        raise ValueError("无效类别或进度")
    choices = TOPICS[topic]
    if stage == "pending":
        choices = ("wait", *choices)
    elif stage == "error":
        choices = ("retry", *choices)
    fallback = {"mode": "local", "step": ACTIONS[choices[0]]}
    channel = route()
    if channel == "local" or not SLOTS.acquire(False):
        return fallback
    try:
        with LOCK:
            now = time.monotonic()
            while CALLS and now - CALLS[0] >= 60:
                CALLS.popleft()
            if len(CALLS) >= 18:
                return fallback
            CALLS.append(now)
        options = "\n".join(k + " " + ACTIONS[k] for k in choices)
        body = {
            "model": MODEL,
            "messages": [
                {"role": "system", "content": PROMPT + "\n" + options},
                {"role": "user", "content": json.dumps({"topic": topic, "stage": stage})},
            ],
            # A 72-token limit caused successful HTTP responses to stop before
            # emitting any JSON. Keep the independent 128-character output cap.
            "temperature": 0, "max_tokens": 1024, "stream": False,
            "thinking": {"type": "disabled"}, "response_format": {"type": "json_object"},
        }
        try:
            raw = complete(body, channel)
        except subprocess.CalledProcessError:
            # One retry for a fast bridge transport failure. Never retry rejected output.
            if channel != "bridge" or time.monotonic() - now > 4:
                raise
            time.sleep(0.3)
            raw = complete(body, channel)
        if not isinstance(raw, str) or len(raw) > 128:
            return fallback
        result = json.loads(raw.strip().removeprefix("```json").removesuffix("```").strip())
        if isinstance(result, dict) and set(result) == {"next"} and result["next"] in choices:
            return {"mode": "model", "step": ACTIONS[result["next"]]}
    except (OSError, subprocess.SubprocessError, ValueError, IndexError, KeyError, TypeError, AttributeError):
        pass
    finally:
        SLOTS.release()
    return fallback
