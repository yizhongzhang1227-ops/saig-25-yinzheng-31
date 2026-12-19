"""Local text evidence only. A visible label is distinct from origin or rights."""

import hashlib
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import tempfile
from threading import Lock
import unicodedata

_compile = Lock()
_ready = None


def prepare():
    """Build a local Vision helper once per source/OS version, with atomic publication."""
    global _ready
    with _compile:
        try:
            src = Path(__file__).resolve().with_suffix(".swift")
            cache = Path(
                os.getenv("YINZHENG_OCR_CACHE") or Path.home() / "Library/Caches/SAIG-Yinzheng"
            )
            cache.mkdir(mode=0o700, parents=True, exist_ok=True)
            tag = hashlib.sha256(src.read_bytes() + platform.platform().encode()).hexdigest()[:16]
            binary = cache.resolve() / ("ocr-" + tag)
            if _ready == binary and binary.is_file():
                return binary
            if platform.system() != "Darwin" or int(platform.mac_ver()[0].split(".")[0]) < 13:
                raise RuntimeError("本地识别需要 macOS 13 或更高版本。")
            if not os.access(binary, os.X_OK):
                developer = subprocess.run(
                    ["/usr/bin/xcode-select", "-p"], capture_output=True, timeout=10
                )
                if developer.returncode:
                    raise RuntimeError("需要先安装 Xcode Command Line Tools 才能启用本地识别。")
                with tempfile.TemporaryDirectory(dir=cache) as temp:
                    candidate = Path(temp) / "ocr"
                    built = subprocess.run(
                        ["/usr/bin/xcrun", "swiftc", "-O", str(src), "-o", str(candidate)],
                        capture_output=True,
                        timeout=120,
                    )
                    if built.returncode:
                        raise RuntimeError("本地识别编译失败，请检查 Swift 和 macOS SDK 版本。")
                    candidate.replace(binary)
            _ready = binary
            return binary
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise RuntimeError("无法准备本地识别，请检查开发工具、缓存目录和文件权限。") from exc


def _clean(text):
    """Normalize OCR confusables in candidate tokens only."""
    text = unicodedata.normalize("NFKC", text).lower()
    text = re.sub(r"(?<![a-z])a[l1](?![a-z])", "ai", text)
    text = re.sub(r"[^a-z0-9\u3400-\u9fff]", "", text)
    text = re.sub(
        r"(?<![a-z])a[l1](?=gc|生成|合成|制|创|製|創|造|繪|绘|作|辅|輔|意象|插[画畫]|il+l?ustration|generated|created|made|$)",
        "ai",
        text,
    )
    return re.sub(r"(by|with|google|using|via)a[l1](?![a-z])", r"\1ai", text)


# A visible disclosure may be worded differently from the recommended Chinese wording.
# Match an explicit action, not just the letters "AI" or a provider name in an article.
_SOURCE = (
    r"ai(?:gc)?(?![a-z])|artificialintelligence|人工智[能慧]|豆包(?:ai)?|即[梦夢](?:ai)?|可[灵靈](?:ai)?|"
    r"midjourney|chatgpt|gptimage\d*|dalle\d*|openai|stablediffusion|"
    r"adobefirefly|firefly|gemini|sora\d*|googleai|文心一格|通[义義]万相"
)
_ACTION = (
    r"生成|合成|[绘繪][制製画畫图圖]|[创創]作|[製制][作图圖]|作[图圖画畫]|"
    r"渲染|智能生成|[辅輔]助(?:生成|[创創]作|[绘繪][画畫]|[制製]作)?"
)
_DISCLOSURE = re.compile(
    r"(?<![a-z])(?:"
    + _SOURCE
    + r")(?:技[术術]|模型|工具|系[统統]|平台|助力|自[动動]|部分|智能|[辅輔]助|算法){0,3}"
    r"(?:" + _ACTION + r")"
    r"|(?:(?<![a-z])|was|contains|partly|fully|imageis)(?:ai|artificialintelligence)(?:generated|created|made|assisted|synthesized|poweredart|artwork)"
    r"|(?:generated|created|made|drawn|designed|synthesized|rendered)(?:with|by|using|via)(?:"
    + _SOURCE
    + r")"
    r"|(?:^|由|含|系|内容|[图圖]片|本[图圖]|使用)aigc(?:$|作品|[图圖]|[内內]容|示意|[创創]作|生成|合成)"
    r"|(?<![a-z])(?:ai|人工智[能慧])(?:意象|[辅輔]助|概念)?插[画畫]"
    r"|(?<![a-z])aiil{1,2}ustration(?:s)?(?![a-z])"
    r"|^synthetic(?:media|image)$"
)
_REJECT = re.compile(
    r"(?:非|禁止|禁用|严禁|不得|不允[许許]|不[准許许]|不[属屬]于|[没沒]有用|[没沒]有?|不[是含]?|无|無|未(?:使用)?|拒[绝絕]|not|non|no)(?:由|用|使用|含)?(?:ai|人工智|generated|madeby|createdby)"
    r"|[竞競比][赛賽]|征集|招募|[讲講]堂|分享[会會]|公[开開][课課]|指南|[简簡]介|介[绍紹]|[辨鉴鑑][别別]"
    r"|(?:教你|教大家|[学學][会會]|用什么|如何用|为什么|[试試]用|[关關]于).{0,12}(?:ai|人工智)"
    r"|howto|training|artclass|webinar|masterclass|contest|competition|introduction|howcan|[应應]用技巧|使用手[册冊]"
    r"|教[学學程]|工作坊|[课課]程|大[赛賽]|[讲講]座|[报報]告|[论論]文|[培集][训訓]|自[查检]|[规規][范範]|办法|法[规規]|[学學][习習]"
    r"|展[览覽]|[论論][坛壇]|[课課][堂程]|[说說]明[书書]|入[门門]|training|exhibition|方法|[识識][别別]|[检檢][测測]|[风風][险險]|什么|為何|为何|怎么|[对對]比"
    r"|如何|[标標][识識]([规規]|[办辦]法|要求|[审審]核|[检檢][测測]|$)|[吗嗎]$|是否|[产產][业業]|tutorial|workshop|guide|course|detection|detector|conference"
)
_AMBIGUOUS = re.compile(
    r"^(?:ai|al|人工智[能慧]|即[梦夢]ai|可[灵靈]ai|豆包ai|aiart|ai作品|[由本图圖片]*ai[设設][计計])$"
)


def _denied(text):
    # Work on intact punctuation: a standalone negative reply differs from "No humans involved".
    q=unicodedata.normalize("NFKC",text).casefold().strip()
    parts=re.split(r"[?？:：]",q,maxsplit=1)
    if len(parts)!=2 or not _DISCLOSURE.search(_clean(parts[0])):
        return False
    return bool(re.fullmatch(r"\s*(?:no(?:pe)?|false|never|否|没有|不是|未使用|並非|并非)[.!。！\s]*",parts[1]))

def _kind(text):
    s = _clean(text)
    if _denied(text) or _REJECT.search(s):
        return "no"
    if _DISCLOSURE.search(s):
        return "yes"
    if _AMBIGUOUS.match(s):
        return "review"
    return "no"


def _same(a, b):
    x, y, w, h = a["box"]
    u, v, p, q = b["box"]
    overlap = max(0, min(x + w, u + p) - max(x, u)) * max(0, min(y + h, v + q) - max(y, v))
    return overlap > 0.58 * min(w * h, p * q)


def _adjacent(lines):
    # Reunite e.g. "AI" and "生成" split into nearby boxes by a decorative background.
    for left in lines:
        a = _clean(left["text"])
        if not (
            a.endswith(("ai", "人工智能", "generatedby", "generatedwith", "madeby", "al"))
            and len(a) <= 16
            and not _REJECT.search(a)
        ):
            continue
        x, y, w, h = left["box"]
        for right in lines:
            u, v, p, q = right["box"]
            if not (
                -0.12 * w < u - (x + w) < min(0.045, w)
                and abs(y + h / 2 - v - q / 2) < 0.5 * max(h, q)
                and min(h, q) >= 0.4 * max(h, q)
            ):
                continue
            joined = left["text"] + " " + right["text"]
            if _kind(joined) == "yes":
                yield {
                    "text": joined,
                    "box": [x, min(y, v), u + p - x, max(y + h, v + q) - min(y, v)],
                    "confidence": min(left["confidence"], right["confidence"]),
                }


def classify(raw):
    lines, seen, matches, review = [], {}, [], []
    for line in raw:
        normalized = _clean(line["text"])
        if not normalized:
            continue
        prior = seen.setdefault(normalized, [])
        if any(_same(old, line) for old in prior):
            continue
        prior.append(line)
        lines.append(line)
    # A crop can split “非 AI 生成” or “AI 生成教程” into an apparent
    # disclosure. Prefer the longer context when it covers the same text.
    exclusions = [(m, _clean(m["text"])) for m in lines if _denied(m["text"]) or _REJECT.search(_clean(m["text"]))]
    for line in lines + list(_adjacent(lines)):
        kind = _kind(line["text"])
        if kind != "no" and any(
            _clean(line["text"]) in full and _same(line, candidate)
            for candidate, full in exclusions
        ):
            continue
        if kind == "yes" and not any(_same(old, line) for old in matches):
            matches.append(line)
        elif kind == "review":
            review.append(line)
    if matches:
        status = "yes"
        reason = "识别到可见的 AI 创作声明，请核对原图位置、大小和文案。"
    elif review:
        status, matches = "review", review
        reason = "仅发现 AI 字样或工具名称，需人工核对是否构成生成声明。"
    else:
        status = "no"
        reason = "未检出明确的可见 AI 声明。低对比度、小字和图形标识可能漏检。"
    return {"status": status, "matches": matches, "lines": lines[:200], "reason": reason}


def detect(path):
    """Never treat an engine failure as a negative finding."""
    try:
        helper = prepare()
        proc = subprocess.run(
            [str(helper), str(Path(path).resolve())], timeout=90, capture_output=True
        )
        if proc.returncode:
            raise RuntimeError("Vision 无法处理该图，请检查文件完整性、分辨率和系统支持。")
        return classify(json.loads(proc.stdout))
    except RuntimeError as exc:
        message = str(exc)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        message = "本地文字识别失败或超时，请重试或人工核对。"
    return {"status": "error", "matches": [], "lines": [], "reason": message}
