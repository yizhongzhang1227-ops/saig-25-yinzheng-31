"""编辑自查，只读 summary 中的证据。编号见 README，与应用帮助一致。

[2]《人工智能生成合成内容标识办法》第二、四至六、十条，先确认适用情形。
[3] GB 45438—2025 §5.2、§6.1、附录 E。§5.2 未规定距边阈值；
下面的定位带、素材完整度和操作优先级是编辑提示，不判定合规或权属。
"""

import re
import unicodedata


_EDGE = 0.12  # 仅作画面定位，按对应轴长的比例
_LABELS = {"1": "属于", "2": "可能", "3": "疑似"}
_LICENSES = ("自有", "已获授权", "开放许可", "公有领域")
_EMPTY = ("", "-", "—", "待核实", "待补", "未提供", "未知", "不详", "待确认", "暂无", "无")
_FIELDS = {
    "material": "素材名",
    "kind": "类型",
    "source": "出处",
    "owner": "权利人或提供方",
    "scope": "用途与期限",
    "proof": "凭证位置",
}


def _check(name, state, detail):
    return dict(name=name, state=state, detail=detail)


def _task(tab, title, detail, priority):
    return priority, dict(tab=tab, title=title, detail=detail)


def _box(item):
    box = item.get("box")
    if not isinstance(box, (list, tuple)) or len(box) != 4:
        return None
    if not all(type(n) in (int, float) and 0 <= n <= 1 for n in box):
        return None
    x, y, w, h = box
    return box if w * h > 0 and x + w <= 1.00001 and y + h <= 1.00001 else None


def _geometry(meta, box):
    # Vision returns oriented coordinates. Older records only retained raw pixel dimensions.
    w, h = meta.get("width"), meta.get("height")
    valid = all(type(n) is int and 0 < n <= 16000 for n in (w, h))
    threshold = (min(w, h) + 19) // 20 if valid else None
    ref = f"字高下限 {threshold} px（短边 5%）" if valid else "核对字高是否达到短边 5%"
    position = _check("边角位置", "unknown", "未能定位，请查看原图四周。")
    height = _check("字高与清晰度", "unknown", f"{ref}，请放大看清晰度。")
    if not box:
        return position, height
    x, y, bw, bh = box
    gaps = (x, y, max(0, 1 - x - bw), max(0, 1 - y - bh))
    near = min(gaps)
    anchor = ("上" if y <= gaps[3] else "下") if min(y, gaps[3]) <= _EDGE else ""
    side = ("左" if x <= gaps[2] else "右") if min(x, gaps[2]) <= _EDGE else ""
    place = side + anchor + "角" if side and anchor else (side or anchor) + "边"
    if near <= _EDGE:
        position = _check("边角位置", "ok", f"识别框靠近{place}。距边 12% 以内仅作定位参考。")
    else:
        position = _check("边角位置", "review", "识别框偏内，请核对文字是否位于画面的边或角。")
    if not valid:
        return position, height
    orientation = str(meta.get("orientation", ""))
    if orientation in ("5", "6", "7", "8"):
        low = high = bh * w
    elif orientation in ("1", "2", "3", "4"):
        low = high = bh * h
    else:
        low, high = bh * min(w, h), bh * max(w, h)
    lo, hi = round(low, 1), round(high, 1)
    approx = f"框高约 {lo:g} px" if lo == hi else f"方向未定，框高约 {lo:g}–{hi:g} px"
    # A rectangle bounds a line, not the glyphs. Never certify size or legibility.
    if high < min(w, h) / 20 - 1e-6:
        hint = "框偏小，请实测字高。"
    elif low < min(w, h) / 20 - 1e-6:
        hint = "请按显示方向实测。"
    elif bw * max(w, h) < low:
        hint = "可能竖排，请逐字量取。"
    else:
        hint = ""
    return position, _check(
        "字高与清晰度",
        "review" if hint else "ok",
        f"{approx}。{ref}。{hint or '框高仅供参考，仍需看清晰度。'}",
    )


def _candidate(item, meta):
    text = re.sub(r"\s+", "", unicodedata.normalize("NFKC", str(item.get("text", ""))))
    # Do not silently substitute OCR "Al" or "A1" for "AI" in a wording check.
    words = bool(
        re.search(r"人工智能|(?<![a-z])AI(?![a-z])", text, re.I) and re.search(r"生成|合成", text)
    )
    pos, height = _geometry(meta, _box(item))
    # All three tests refer to one candidate. Never borrow the corner or height of another.
    return (words, pos["state"] == "ok", height["state"] == "ok"), pos, height


def _visual(row, meta, signal, todo):
    ocr = row.get("ocr") or {}
    auto = ocr.get("status", "working")
    user = row.get("review")
    decision = user if user in ("yes", "no") else auto
    status = "unknown"
    pos, size = _geometry(meta, None)
    if decision == "yes":
        choices = [m for m in ocr.get("matches") or [] if isinstance(m, dict) and m.get("text")]
        if auto == "yes" and choices:
            options = [_candidate(m, meta) for m in choices]
            i = max(range(len(options)), key=lambda n: options[n][0])
            (words, edge, scale), pos, size = options[i]
            state = "ok" if words else "review"
            prefix = f"按第 {i + 1} 处初检。" if len(choices) > 1 else ""
            detail = prefix + (
                "识别到 AI 或人工智能，以及生成或合成。"
                if words
                else "发现创作提示，未读全中文标识要素。"
            )
            if not words:
                todo.append(
                    _task(
                        "check",
                        "核对标识用语",
                        "按原图核对「AI／人工智能」和「生成／合成」两组文字。",
                        15,
                    )
                )
            elif not edge or not scale:
                todo.append(
                    _task(
                        "check",
                        "核对角标位置" if not edge else "实测文字高度",
                        pos["detail"] if not edge else size["detail"],
                        16,
                    )
                )
            return [_check("画面声明", state, detail), pos, size], True
        detail = "人工确认有标识，需在原图核对用语。" if user else "未保存可供定位的文字。"
        status = "review"
        todo.append(
            _task("check", "对照原图核实", "缺少可用的定位框，请看文字、边角位置和实际字高。", 14)
        )
    elif decision == "no":
        detail = "人工复核未见标识。" if user else "未检出明确声明，不能据此判断图片来源。"
        if signal:
            status = "review"
            detail = f"{signal}。" + detail
            todo.append(
                _task(
                    "check",
                    "核对画面与来源",
                    f"{signal}，画面未见明确声明。请核实适用情形和原图。",
                    10,
                )
            )
    elif decision == "working":
        detail = "正在本机识别文字。"
        todo.append(_task("check", "等待识别结果", "请等文字识别完成后再核对画面。", 30))
    elif decision == "review":
        status = "review"
        detail = "只发现疑似提示，请对照原图。"
        todo.append(_task("check", "确认是否有标识", "单独的 AI 字样或工具名未必是生成声明。", 12))
    else:
        detail = "本机识别未完成，暂无自动结论。"
        todo.append(
            _task("check", "重新识别或人工复核", "检查原文件能否打开，识别失败不计作未检出。", 6)
        )
    if decision != "yes":
        pos = _check("边角位置", "unknown", "暂无可核对的声明位置。")
        size = _check("字高与清晰度", "unknown", "暂无可核对的文字框。")
    return [_check("画面声明", status, detail), pos, size], decision == "yes"


def _label(meta):
    records = meta.get("records") or []
    if (
        meta.get("state") == "present"
        and isinstance(records, list)
        and len(records) == 1
        and isinstance(records[0], dict)
    ):
        return _LABELS.get(str(records[0].get("Label")))


def _files(meta, output, visible, ai, todo):
    state = meta.get("state")
    label = _label(meta)
    copy = _label((output or {}).get("meta") or {})
    if state == "protected":
        orig = _check("原件隐式标识", "review", "含受保护信息或既有线索，只读保留。")
        todo.append(
            _task("meta", "查阅受保护的原件", "查看保护原因，向来源方核实原始文件和凭证。", 5)
        )
    elif label:
        orig = _check(
            "原件隐式标识",
            "ok" if label == "属于" else "review",
            f"原件声明为「{label}」，保留原值。",
        )
        if label != "属于":
            todo.append(
                _task("meta", "核实原件声明", f"原件标注「{label}」，请向提供方核实制作记录。", 17)
            )
    elif state == "none":
        gap = not output and (visible or ai)
        orig = _check("原件隐式标识", "review" if gap else "unknown", "在支持的字段中未检出声明。")
        if gap:
            todo.append(
                _task(
                    "meta", "核对文件声明", "先向制作方确认。有权首次声明时才可另存带标识副本。", 19
                )
            )
    else:
        orig = _check("原件隐式标识", "unknown", "未能可靠读取原件声明。")
        todo.append(_task("meta", "确认原件可读", "查看文件状态，向提供方索取未损坏的原件。", 4))
    if output is None:
        saved = _check("副本隐式标识", "unknown", "没有生成副本。")
    elif not copy or state != "none":
        saved = _check("副本隐式标识", "review", "副本记录异常，下载前请重新读回。")
        todo.append(_task("meta", "复验副本", "核对声明和文件摘要，确认与先前记录一致。", 3))
    else:
        saved = _check(
            "副本隐式标识", "ok" if copy == "属于" else "review", f"副本读回「{copy}」，原件未变。"
        )
        if copy != "属于":
            todo.append(
                _task("meta", "核实副本声明", f"副本记录为「{copy}」，请复核制作依据。", 18)
            )
    return [orig, saved]


def _is_ai(entry):
    return "".join(str(entry.get("kind")).upper().split()) in ("AI生成", "AI合成", "AI生成合成")


def _source(entries, todo):
    if not entries:
        todo.append(
            _task("source", "登记素材来源", "逐项记录图案、照片或字体的来源、许可和凭证。", 25)
        )
        return _check("来源与授权", "missing", "尚未登记素材。")
    issues = []
    for index, entry in enumerate(entries, 1):
        license = entry.get("license")
        absent = [name for k, name in _FIELDS.items() if str(entry.get(k) or "").strip() in _EMPTY]
        if _is_ai(entry) and str(entry.get("model") or "").strip() in _EMPTY:
            absent.append("模型记录")
        if license == "未获授权":
            issues.append((1, f"第 {index} 项未获授权", "先取得适用许可或换用有权使用的素材。"))
        elif license not in _LICENSES:
            issues.append(
                (8, f"第 {index} 项授权待核实", "核对用途、期限及相应许可，再更新授权状态。")
            )
        elif absent:
            issues.append((24, f"第 {index} 项缺少依据", "请补充" + "、".join(absent) + "。"))
    if not issues:
        return _check("来源与授权", "ok", f"{len(entries)} 项已登记，凭证与使用范围仍需自行核实。")
    priority, title, hint = min(issues, key=lambda issue: issue[0])
    todo.append(_task("source", title, hint, priority))
    return _check(
        "来源与授权",
        "missing" if priority != 8 else "review",
        f"{len(entries)} 项中有 {len(issues)} 项待处理。{title}。{hint}",
    )


def assess(r):
    """Assess a decoded work record; never modify results, metadata or registration."""
    meta, output = r.get("meta") or {}, r.get("output")
    entries = [m for m in r.get("materials") or [] if isinstance(m, dict)]
    ai = any(_is_ai(m) for m in entries)
    original, saved = _label(meta), _label((output or {}).get("meta") or {})
    signal = (
        f"原件标注「{original}」"
        if original
        else f"副本标注「{saved}」"
        if saved
        else "台账有 AI 素材"
        if ai
        else ""
    )
    todo = []
    checks, visible = _visual(r, meta, signal, todo)
    checks += _files(meta, output, visible, ai, todo)
    checks.append(_source(entries, todo))
    tasks, tabs = [], set()
    for _, task in sorted(todo, key=lambda pair: pair[0]):
        if task["tab"] not in tabs:
            tabs.add(task["tab"])
            tasks.append(task)
    level = (
        "action" if any(c["state"] == "missing" for c in checks) else "review" if tasks else "clear"
    )
    return dict(
        level=level,
        title=tasks[0]["title"] if tasks else "暂无待补事项",
        summary=tasks[0]["detail"] if tasks else "发布前仍须核实创作过程、实际许可与平台声明要求。",
        checks=checks,
        tasks=tasks,
    )
