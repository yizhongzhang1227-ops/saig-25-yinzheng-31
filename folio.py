"""印证 3.1 · 单文件审稿册。原件按原字节附存，扩展格式另生成屏幕检查预览。"""

import base64
import hashlib
import html
import json
from datetime import datetime

import formats


def _e(value):
    return html.escape(str(value) if value is not None else "", quote=True)


def _date(value):
    try:
        date = datetime.fromisoformat(value)
        return date.strftime("%Y-%m-%d %H:%M:%S %z").rstrip()
    except (TypeError, ValueError):
        return _e(value)


def _b64(data):
    return base64.b64encode(data).decode("ascii")


def _art():
    """自绘江城意象。装饰图不取用、不覆盖、不改写用户作品。"""
    bridge = []
    for i in range(7):
        x = 120 + 78 * i
        bridge.append(f'<path d="M{x} 181h78m-78 0 13 -16 13 16 13 -16 13 16 13 -16 13 16" />')
        bridge.append(f'<path d="M{x} 181v-16h78v16m-39 0v-16" stroke-width="1"/>')
        bridge.append(f'<path d="M{x - 5} 186h10l-2 4 2 19h-10l2-19z" fill="#234b42"/>')
    water = []
    for n in range(53):
        x, y = (n * 57 + 82) % 480 + 80, 207 + (n * 17) % 56
        water.append(f'<path d="M{x} {y}h{12 + (n * 7) % 48}"/>')
    tower = []
    for level, width in enumerate([14, 20, 26, 32, 39]):
        y = 53 + level * 18
        tower.append(
            f'<path d="M{538 - width + 6} {y}h{2 * width - 12}v18h{-2 * width + 12}Z" fill="#a44b30"/>'
        )
        for j in range(-width + 9, width - 6, 6):
            tower.append(f'<path d="M{538 + j} {y}v13" stroke="#ffcd88" stroke-width="2"/>')
        tower.append(
            f'<path d="M{538 - width - 4} {y - 3}q5 7 {width + 4} -8q{width - 4} 15 {width + 4} 8l-6 6h{-2 * width + 4}Z" fill="#23463b"/>'
        )
    return (
        """<svg aria-hidden="true" viewBox="0 0 620 270" preserveAspectRatio="xMaxYMax meet">
    <defs>
    <linearGradient id="haze"><stop stop-color="#f6c976" stop-opacity="0"/>
    <stop offset=".56" stop-color="#ffbf65" stop-opacity=".72"/><stop offset="1" stop-color="#e8a552"/></linearGradient>
    <linearGradient id="fog"><stop stop-color="#fbefd6"/><stop offset="1" stop-color="#fbefd6" stop-opacity="0"/></linearGradient>
    <pattern id="lines" width="6" height="5" patternUnits="userSpaceOnUse">
    <path d="M0 4h6" stroke="#993e24" stroke-opacity=".13" stroke-width=".7"/></pattern></defs>
    <path d="M0 200h620v70H0Z" fill="url(#haze)"/>
    <circle cx="355" cy="100" r="76" fill="#e97744"/>
    <circle cx="355" cy="100" r="76" fill="url(#lines)"/>
    <path d="M132 55h130m-65 6h107m124 16h111m-91 5h60m-288 34h103m-30 5h109" stroke="#f1d6a6" fill="none" stroke-width="2"/>
    <path d="M0 200Q94 164 148 174T281 156T380 137T445 123T550 136L620 89V200Z" fill="#c8b480"/>
    <path d="M106 200Q165 166 214 175T334 153T445 161T547 149L620 134V202Z" fill="#81906a"/>
    <path d="M538 56V23M534 41l4-13 4 13" stroke="#143c31" stroke-width="2" fill="#285042"/>"""
        + "".join(tower)
        + """
    <path d="M351 201Q422 169 447 140T504 126Q537 134 565 127T620 86V208Z" fill="#47654c"/>
    <path d="M422 205Q446 159 499 152T620 120V209Z" fill="#285042"/>
    <path d="M88 181H620v6H88z" fill="#204838"/>
    <g fill="none" stroke="#204838" stroke-width="1.7">"""
        + "".join(bridge)
        + """</g>

    <g stroke="#996333" stroke-width="1" opacity=".65">"""
        + "".join(water)
        + """</g>
    <g fill="none" stroke="#294c40" stroke-width="2" stroke-linecap="round">
    <path d="M228 74q6 -1 11 5 3-7 10-8m7-23q5-1 9 3 3-5 9-6m-65 47q5 0 8 4 1-4 7-6"/></g>
    <g transform="translate(229,223)">
    <path d="M-12 0H73l-15 10H-3Z" fill="#294636"/>
    <path d="M0 0v-11h56v11M12-12v-7h26v7" fill="#f8df9f" stroke="#294636" stroke-width="2"/>
    <path d="M5-6h47" stroke="#974329" stroke-width="5" stroke-dasharray="5 2"/>
    <path d="M26-18v-12l16 5-16 4" fill="#ad3926" stroke="#ad3926"/>
    <path d="M-14 15h69m-60 5h38" stroke="#345446" stroke-width="2"/></g>
    <path d="M520 270Q546 233 578 233T620 194V270Z" fill="#183e34"/>
    <path d="M0 0h240v270H0Z" fill="url(#fog)"/></svg>"""
    )


_LABELS = {
    "yes": "有标识",
    "no": "未检出",
    "error": "识别失败",
    "working": "识别中",
    "review": "待复核",
    "present": "已读取",
    "none": "未检出",
    "protected": "保护只读",
    "invalid": "异常",
}
_FILTERS = (
    ("all", "全部"),
    ("todo", "资料待补"),
    ("mismatch", "仅隐式"),
    ("review", "显式待复核"),
    ("copy", "已有副本"),
    ("signed_gap", "签名与角标待核"),
)


def _gaps(m):
    fields = (
        ("material", "素材名称"),
        ("kind", "类型"),
        ("owner", "权利人"),
        ("source", "来源"),
        ("proof", "凭证位置"),
        ("scope", "使用范围"),
    )
    empty = {"", "-", "—", "待核实", "待补", "未提供", "未知", "不详", "待确认", "暂无", "无"}
    missing = [title for key, title in fields if (m.get(key) or "").strip() in empty]
    if m.get("license") not in ("自有", "已获授权", "开放许可", "公有领域"):
        missing.append("未获授权" if m.get("license") == "未获授权" else "授权待核实")
    ai = "".join(m.get("kind", "").upper().split()) in ("AI生成", "AI合成", "AI生成合成")
    if ai and (m.get("model") or "").strip() in empty:
        missing.append("生成模型及版本")
    return missing


def _flags(row):
    verdict = row["review"] or row["ocr"]["status"]
    flags = ["all"]
    if not row["materials"] or any(_gaps(m) for m in row["materials"]):
        flags.append("todo")
    if row["meta"]["records"] and verdict != "yes":
        flags.append("mismatch")
    if verdict not in ("yes", "no"):
        flags.append("review")
    if row["output"]:
        flags.append("copy")
    if _signature_gap(row):
        flags.append("signed_gap")
    return flags


def _photo(row, originals):
    raw = originals.get(row["id"])
    fmt = row["meta"]["format"]
    header = {"png": b"\x89PNG\r\n\x1a\n", "jpeg": b"\xff\xd8"}.get(fmt)
    if not raw or hashlib.sha256(raw).hexdigest() != row["digest"]:
        raise ValueError("原件缺失或与登记的 SHA-256 不符，请核对原件或改用无图版")
    if fmt in formats.READ_ONLY and formats.identify(raw) == fmt:
        # 检查图和原件分别保存。浏览器只渲染检查图，原件不进入缩略图或交互脚本。
        preview = formats.preview(raw)
        return (
            f'<template data-original="{fmt}" data-sha256="{_e(row["digest"])}">{_b64(raw)}</template>'
            f'<img data-preview="{fmt}" src="data:image/jpeg;base64,{_b64(preview)}" '
            f'alt="{_e(row["name"])} 的检查预览，非原件" draggable="false">'
        )
    if not header or not raw.startswith(header):
        raise ValueError("原件格式与登记不一致，无法生成图文册。请核实原文件。")
    return f'<img src="data:image/{fmt};base64,{_b64(raw)}" alt="{_e(row["name"])} 的原图">'


def _publication(gate):
    """只展示服务器保存的判断与任务。旧数据不臆造发布结论。"""
    if not gate:
        return ""
    tone = {"red": "stop", "amber": "verify", "green": "checked"}.get(gate.get("state"), "pending")
    title = _e(gate.get("title") or "等待核实")
    label = _e(gate.get("label") or "待核对")
    lead = "先处理" if gate.get("tasks") else "当前状态"
    summary = _e(gate.get("summary"))
    return (f'<section class="publication {tone}"><span>发布前结论<b>{label}</b></span>'
            f'<div><h4>{lead}　{title}</h4><p>{summary}</p></div></section>')


def _scorecard(model, gate):
    def show(item, index):
        model_name = _e(item.get("model") or ("PE-Core Tiny" if index == 8 else "CapCheck ViT-B/16"))
        if model_name.startswith("onnx-community/ai-image-detection-ONNX · "):
            model_name = "CapCheck ViT-B/16 · 量化 ONNX"
        revision = _e((item.get("revision") or "")[:12])
        if revision:
            model_name += " · " + revision
        score = item.get("score")
        if item.get("state") == "scored" and type(score) in (int, float) and 0 <= score <= 1:
            mark = f"{score * 100:.1f} / 100"
        else:
            mark = {"error": "评分失败", "unavailable": "未启用"}.get(item.get("state"), "未评分")
        return f'<p class="score"><b>{mark}</b><span>{model_name} [{index}]</span></p>'

    first = show(model, 8)
    second = show(model.get("second") or {}, 9) if ("second" in model or gate) else ""
    comparison = _e(gate.get("comparison"))
    if comparison:
        comparison += "　·　"
    alert = '<b class="red">证据冲突，需复核　</b>' if gate.get("conflict") else ""
    return ('<div class="signal"><h4>05　生成类评分</h4>'
            f'<div>{first}{second}<p>{alert}{comparison}仅供排序，非概率</p></div></div>')


def _evidence(ocr):
    parts = []
    for hit in ocr.get("matches", []):
        location = ""
        if hit.get("box") and len(hit["box"]) == 4:
            x, y, w, h = hit["box"]
            location = (
                "左中右"[min(2, max(0, int(3 * (x + w / 2))))]
                + "上中下"[min(2, max(0, int(3 * (y + h / 2))))]
            ).replace("中中", "中心")
        parts.append(f'<p class="quote"><small>{location}</small>{_e(hit["text"])}</p>')
    return "".join(parts) or f"<p>{_e(ocr.get('reason') or '没有可展示的文字证据。')}</p>"


def _records(meta, prefix):
    entries = []
    for i, rec in enumerate(meta.get("records", [])):
        sources = meta.get("sources", [])
        src = sources[i] if i < len(sources) else "元数据"
        attr = {"1": "属于", "2": "可能", "3": "疑似"}.get(rec.get("Label"), "待核")
        provider = _e(rec.get("ContentProducer") or "服务方待核")
        ident = _e(rec.get("ProduceID") or "制作编号待核")
        details = _e(json.dumps(rec, ensure_ascii=False, indent=2))
        entries.append(
            f'<p class="record">AI 声明 · {attr}　{provider}　{ident}</p>'
            f"<details><summary>{prefix}字段　{_e(src)}</summary><pre>{details}</pre></details>"
        )
    return "".join(entries)


def _material(m, n):
    gaps = _gaps(m)
    owner = _e(m.get("owner") or "权利人待核")
    issue = f'<p class="issue">需核对　{_e("、".join(gaps))}</p>' if gaps else ""
    lines = []
    for key, label in (
        ("source", "来源"),
        ("proof", "凭证"),
        ("scope", "用途与期限"),
        ("model", "生成模型"),
        ("note", "备注"),
    ):
        if m.get(key):
            lines.append(f"<p><span>{label}</span>{_e(m[key])}</p>")
    return (
        f'<div class="material"><h4><i>{n:02}</i> {_e(m["material"])}'
        f'<b class="{"red" if gaps else "green"}">{_e(m["license"])}</b></h4>'
        f"<p><span>{_e(m['kind'])}</span>{owner}</p>{''.join(lines)}{issue}</div>"
    )


def _digest(label, value):
    return f'<div class="digest">{label} SHA-256<code>{_e(value)}</code></div>'


def _signature_gap(row):
    cert = ((row.get("layers") or {}).get("certificate") or {})
    return (cert.get("state") == "trusted" and cert.get("creation") in ("generated", "edited")
            and (row["review"] or row["ocr"]["status"]) != "yes")


def _layer_groups(row):
    """Keep signature, pixel signals and model scores distinct. Never infer an absent score."""
    layers = row.get("layers")
    if not isinstance(layers, dict):
        return ""
    cert = layers.get("certificate") or {}
    sd = layers.get("watermark") or {}
    synth = layers.get("synthid") or {}
    model = layers.get("model") or {}
    verdict = layers.get("verdict") or {}
    stage = {"working": "检查中", "ready": "已记录", "partial": "部分可用",
             "pending": "尚待检查", "error": "检查异常"}.get(layers.get("state"), "未完成")
    signed = {"trusted": "签名可信", "untrusted": "签名未受信", "invalid": "凭证校验异常",
              "unavailable": "组件未启用", "not_found": "未发现嵌入凭证",
              "error": "验证未完成"}.get(cert.get("state"), "未检查")
    title = _e(verdict.get("title") or "来源待核实")
    description = _e(verdict.get("detail") or "请核对创作记录、交付原件和实际发布场景。")
    conflict = verdict.get("kind") == "conflict"
    if _signature_gap(row):
        if "可见标识" in description or "画面声明尚未确认" in description:
            description = f'<b class="red">{description}</b>'
        else:
            description += '<b class="red">签名可信，尚未确认可见角标。请核对画面提示。</b>'

    if cert.get("state") == "trusted":
        signatory = _e(cert.get("signer") or "签名者名称未披露")
        creation = {"generated": "记录 AI 生成", "edited": "记录生成式编辑或置入"}.get(
            cert.get("creation"), "未确认 AI 生成或编辑")
        tool = " / ".join(_e(cert.get(k)) for k in ("tool", "tool_version") if cert.get(k))
        timing = {True: "时间戳可信", False: "时间戳未受信"}.get(
            cert.get("timestamp_trusted"), "时间戳未确认")
        cert_note = " · ".join(s for s in (signatory, tool, creation, timing) if s)
    else:
        cert_note = _e(cert.get("message") or "无可用签名结论。")
        if cert.get("state") == "pending":
            cert_note = ""

    marks = {"detected": "检出", "not_detected": "未检出", "unavailable": "暂不可用",
             "unchecked": "未核验", "error": "检查失败"}
    sd_status = marks.get(sd.get("state"), "未检查")
    if sd.get("state") == "detected" and sd.get("marker"):
        sd_status += " " + _e(sd["marker"])
    sid_status = marks.get(synth.get("state"), "未核验")
    via = {"web": "OpenAI 官网结果人工登记，按原件摘要匹配",
           "api": "OpenAI API 返回记录"}.get(synth.get("via"), "")
    checked = _date(synth["checked_at"]) if synth.get("checked_at") else ""
    synth_line = " · ".join(s for s in ("SynthID " + sid_status, via, checked) if s)
    scores = _scorecard(model, row.get("gate") or {})
    date = _date(layers["ts"]) if layers.get("ts") else ""
    result_class = "origin caution" if conflict else "origin"
    return f'''<section class="layers" aria-label="来源证据">
<div class="{result_class}"><h3>{title}<small>{stage}　{date}</small></h3><p>{description}</p></div>
<div class="signal"><h4>03　C2PA 凭证</h4><p><b>{signed}</b>　{cert_note}</p></div>
<div class="signal"><h4>04　像素水印</h4><p><b>本机 SD V1 / SDXL　{sd_status}</b><br>{synth_line}</p></div>
{scores}
</section>'''


def _leaf(row, n, flags, originals, batch):
    title, meta, ocr = _e(row["name"]), row["meta"], row["ocr"]
    extra = _layer_groups(row)
    publication = _publication(row.get("gate"))
    first, second = ("01　", "02　") if extra else ("", "")
    review, output = row["review"], row["output"]
    initial = _LABELS[ocr["status"]]
    final = _LABELS[review] if review else initial
    image = _photo(row, originals) if originals else ""
    facts = (
        f"{_e(meta['format'].upper())}　{int(meta['width'])} × {int(meta['height'])} px"
        f"　{int(row['size']) / 1024:,.0f} KiB"
    )
    if image and meta["format"] in formats.READ_ONLY:
        facts = '<b class="red">仅供检查 · 非原件</b>' + facts
    photo = f"<figure>{image}<figcaption>{facts}</figcaption></figure>" if image else ""
    note = []
    if "mismatch" in flags:
        note.append("原件有隐式记录，请对照画面核实可见标识。")
    if "review" in flags:
        note.append("显式判读尚未确定，请人工复核。")
    if meta["state"] in ("protected", "invalid"):
        note.append("原件保护只读，请另核历史声明与凭证。")
    if "todo" in flags:
        note.append("请补充素材来源或核对授权。")
    advice = (row.get("advice") or {}).get("summary")
    if advice:
        note = [advice]
    attention = f"<aside>{_e(''.join(note))}</aside>" if note and not publication else ""
    if publication:
        others = (row["gate"].get("tasks") or [])[1:]
        remaining = "".join(
            f'<li><b>{_e(t.get("title"))}</b>　{_e(t.get("detail"))}</li>'
            for t in others if isinstance(t, dict)
        )
        if remaining or note:
            attention = ('<details class="remaining"><summary>查看补充复核提示</summary>'
                         f'<p>{_e("".join(note))}</p><ul>{remaining}</ul></details>')
    measure = row.get("measure")
    measured = (
        f"<p>人工估测字高 <b>{int(measure['px'])} px</b>　短边 5% 参考阈值 {int(measure['threshold'])} px</p>"
        f'<p class="sub">{_date(measure["ts"])} · 仅供复核，不作合规判定。</p>'
        if measure
        else ""
    )
    evidence = (
        f'<div class="proof"><h3>{first}显式标识<b>{final}</b></h3>'
        f'<p class="sub">自动初判 · {initial}　人工复核 · {_LABELS.get(review, "未复核")}</p>'
        f"{_evidence(ocr)}{measured}</div>"
    )
    hidden = (
        f'<div class="proof"><h3>{second}原件隐式标识<b>{_LABELS[meta["state"]]}</b></h3>'
        f"<p>{_e(meta['message'])}</p>{_records(meta, '原件')}</div>"
    )
    copy = (
        '<div class="proof"><h3>标识副本<b>已留存读回记录</b></h3>'
        f"<p>{_date(output['ts'])}</p>{_records(output['meta'], '副本')}</div>"
        if output
        else '<p class="sub copy">未生成标识副本</p>'
    )
    sources = "".join(_material(m, i) for i, m in enumerate(row["materials"], 1))
    status = "资料待补" if "todo" in flags else "已有登记"
    if not sources:
        sources = '<p class="unfilled">尚未登记。请在原工作台逐项填写照片、插画、字体等素材的来源、权利人、用途和凭证位置。</p>'
    fingerprint = _digest("原件", row["digest"]) + (
        _digest("副本", output["digest"]) if output else ""
    )
    return f'''<article id="w{n}" class="{"expanded" if extra else "basic"}" data-tags="{" ".join(flags)}">
<div class="cap"><span>印证　 /　 {batch}</span><a href="#index">↑ 返回目录</a></div>
<header><i>{n:02}</i><div><h2>{title}</h2><p>导入于 {_date(row["ts"])}　<span>{"原件随册" if image else "无图版"}</span>{"" if image else "　" + facts}</p></div></header>
{publication}<div class="spread">{photo}<section>{evidence}{hidden}{copy}</section></div>
{extra}{attention}
<div class="sources"><h3>素材来源与授权 <b class="{"red" if "todo" in flags else "green"}">{status}</b></h3>{sources}</div>
<footer>{fingerprint}<p>本地自查记录　·　授权由登记人提供，未作权属认证。</p></footer>
</article>'''


def _index(row, n, tags):
    implicit = _LABELS[row["meta"]["state"]]
    explicit = _LABELS[row["review"] or row["ocr"]["status"]]
    name = _e(row["name"])
    verdict = ((row.get("layers") or {}).get("verdict") or {}).get("title")
    summary = ""
    gate = row.get("gate") or {}
    if gate:
        style = "red" if gate.get("state") == "red" or gate.get("conflict") else "green"
        notice = " · 证据冲突" if gate.get("conflict") else ""
        summary = f'<small class="{style}">{_e(gate.get("label"))}{notice}</small>'
    elif "signed_gap" in tags:
        summary = '<small class="red">签名与角标待核</small>'
    elif verdict:
        summary = f'<small>{_e(verdict)}</small>'
    return (
        f'<a class="entry" href="#w{n}" data-tags="{" ".join(tags)}" title="{name}">'
        f"<i>{n:02}</i><div><b>{name}</b><small>显式 {explicit}　隐式 {implicit}</small>{summary}</div></a>"
    )


def build(name: str, items: list, originals: dict, sample: bool = False) -> bytes:
    """在调用者的同一批次快照上构建。传入空字典只输出文字，非空则校验全部原件。"""
    batch = _e(name)
    groups = [_flags(row) for row in items]
    counts = {key: sum(key in group for group in groups) for key, _ in _FILTERS}
    filters = "".join(
        f'<button data-filter="{key}" aria-pressed="{"true" if key == "all" else "false"}">'
        f"{title}<span>{counts[key]}</span></button>"
        for key, title in _FILTERS if key != "signed_gap" or counts[key]
    )
    totals = (
        (len(items), "作品总数"),
        (sum((r["review"] or r["ocr"]["status"]) == "yes" for r in items), "显式有标识"),
        (sum(bool(r["meta"]["records"]) for r in items), "隐式有记录"),
        (counts["todo"], "资料待补"),
    )
    stats = "".join(f"<p><strong>{num:02}</strong>{title}</p>" for num, title in totals)
    index = "".join(_index(row, n, groups[n - 1]) for n, row in enumerate(items, 1))
    leaves = "".join(
        _leaf(row, n, groups[n - 1], originals, batch) for n, row in enumerate(items, 1)
    )
    sign = lambda data: _b64(hashlib.sha256(data.encode("utf-8")).digest())
    policy = (
        f"default-src 'none'; img-src data:; style-src 'sha256-{sign(_STYLE)}'; "
        f"script-src 'sha256-{sign(_SCRIPT)}'; form-action 'none'; base-uri 'none'"
    )
    stamp = datetime.now().astimezone().strftime("%Y.%m.%d　%H:%M %z")
    kind = "图文" if originals else "无图"
    privacy = (
        "含完整原件及其元数据，请妥善保管。"
        if originals
        else "本册未嵌入原图，仍含文字证据和素材登记。"
    )
    if originals and any(r["meta"]["format"] in formats.READ_ONLY for r in items):
        privacy += "WebP 和 HEIC / HEIF 原件随册附存，所示 JPEG 仅供检查。"
    sample_note = "模拟样图，仅供演示。　" if sample else ""
    publication = ""
    gates = [r.get("gate") for r in items if r.get("gate")]
    if gates:
        tallies = [f"{name} {sum(g.get('state') == key for g in gates)} 件"
                   for key, name in (("red", "标识缺口"), ("amber", "需要复核"),
                                     ("green", "已完成检查"), ("wait", "检查中"))]
        total = sum(bool(g.get("conflict")) for g in gates)
        publication = '<p class="tallies">' + "　·　".join(tallies) + f"　｜　其中证据冲突 {total} 件</p>"
    provenance = ""
    if any(isinstance(r.get("layers"), dict) for r in items):
        provenance = (
            '<p class="refs">[5] 签名核对 · c2pa-python 0.39.2 与 C2PA 签名信任列表，未联网核查撤销。'
            ' [6] 本机固定水印 · CompVis SD V1 与 Stability AI SDXL 的公开 dwtDct 标记。'
            ' [7] OpenAI Verify / Content Provenance API · Google DeepMind SynthID，官网记录由人登记。'
            ' [8] 生成类评分 · Deckard618/imdet，PE-Core Tiny，pe_tiny/model.onnx，修订 17e493fd263f。'
            ' [9] 交叉核对 · onnx-community/ai-image-detection-ONNX，CapCheck ViT-B/16，量化 ONNX，修订 e3cfe99f2841。'
            ' 导出和打开本册均不会上传图片。</p>'
        )
    return f'''<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="{policy}">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>印证 · {batch} · {kind}审稿册</title>
<style>{_STYLE}</style></head><body class="{"illustrated" if originals else "text-only"}">
<main><section class="cover">
<div class="hero">{_art()}<div class="brand"><span>印</span>印证 <small>YINZHENG　/　3.1</small></div>
<h1>{kind}<em>审稿册</em></h1><h2>{batch}</h2><time>{stamp}</time></div>
<div class="stats">{stats}</div>
<div class="intro"><p><b>{sample_note}本地自查，非权属证明。</b>{privacy}</p>
<p>显式以复核为先，隐式仅统计原件。未检出不代表人工创作。副本仅列读回记录。发布需按适用情形声明 [2]。</p>{publication}</div>
<div id="index"><div class="tools"><h2>作品目录</h2><button id="print">打印当前结果 ↗</button></div>
<nav aria-label="筛选作品">{filters}</nav><p id="selection" aria-live="polite">全部　·　{len(items)} 件</p>
<p id="empty" {"" if not items else "hidden"}>当前没有符合条件的作品。</p><div class="catalog">{index}</div></div>
<p class="footnote">文字识别 · Apple Vision VNRecognizeTextRequest Revision 3 [1]，系统权重版本未公开。显式用语、位置和清晰度需人工核对。隐式字段参考 GB 45438—2025 附录 E [3] 和图片文件指南 [4]。本册不核验权利人身份或授权真伪。</p>
<p class="refs">[1] Apple Developer · VNRecognizeTextRequestRevision3　[2]《人工智能生成合成内容标识办法》　[3] GB 45438—2025　[4] 全国网络安全标准化技术委员会秘书处 · TC260-PG-20259A 第 6 节。封面为 AI 辅助绘制的江城意象。</p>{provenance}
</section>{leaves}</main><script>{_SCRIPT}</script></body></html>'''.encode("utf-8")


_SCRIPT = """'use strict';
const find = x => document.querySelector(x);
const entries = [...document.querySelectorAll('.entry')];
const leaves = [...document.querySelectorAll('article')];
const buttons = [...document.querySelectorAll('[data-filter]')];
const compact = n => {
  const list = find('.catalog').classList;
  list.toggle('compact', n > 0 && n <= 6);
  list.toggle('quartet', n === 4);
};
compact(entries.length);
const viewer = document.createElement('dialog');
const controls = document.createElement('div');
const surface = document.createElement('div');
const zoom = document.createElement('button');
const modeLabel = document.createElement('span');
modeLabel.className = 'red';
const dismiss = document.createElement('button');
viewer.setAttribute('aria-label', '原图查看');
controls.append(zoom, modeLabel, dismiss);
surface.className = 'surface';
viewer.append(controls, surface);
document.body.append(viewer);
dismiss.textContent = '关闭 ×';
dismiss.addEventListener('click', () => viewer.close());
viewer.addEventListener('close', () => surface.replaceChildren());
zoom.addEventListener('click', () => {
  const actual = surface.classList.toggle('actual');
  zoom.textContent = actual ? '适应宽度' : zoom.dataset.label;
});
entries.forEach((el, i) => {
  const img = leaves[i].querySelector('figure img');
  if (!img) return;
  const preview = !!img.dataset.preview;
  const thumb = img.cloneNode(false);
  thumb.alt = '';
  el.prepend(thumb);
  if (typeof viewer.showModal !== 'function') return;
  const enlarge = document.createElement('button');
  enlarge.className = 'enlarge';
  const caption = preview ? '放大预览' : '放大原图';
  enlarge.setAttribute('aria-label', caption);
  enlarge.textContent = caption + ' ↗';
  img.closest('figure').querySelector('figcaption').append(enlarge);
  img.addEventListener('click', () => enlarge.click());
  enlarge.addEventListener('click', () => {
    surface.classList.remove('actual');
    zoom.dataset.label = preview ? '预览尺寸' : '原始尺寸';
    zoom.textContent = zoom.dataset.label;
    modeLabel.textContent = preview ? '仅供检查 · 非原件' : '原图';
    viewer.setAttribute('aria-label', preview ? '检查预览' : '原图查看');
    surface.replaceChildren(img.cloneNode(false));
    viewer.showModal();
    surface.scrollTo(0,0);
  });
});
buttons.forEach(btn => btn.addEventListener('click', () => {
  let count = 0;
  const filter = btn.dataset.filter;
  buttons.forEach(b => b.setAttribute('aria-pressed', String(b === btn)));
  entries.forEach((el, i) => {
    const show = el.dataset.tags.split(' ').includes(filter);
    el.hidden = leaves[i].hidden = !show;
    count += Number(show);
  });
  compact(count);
  find('#empty').hidden = count !== 0;
  find('#selection').textContent = btn.firstChild.textContent + '　·　' + count + ' 件';
  find('#print').disabled = !count;
}));
find('#print').disabled = !entries.length;
find('#print').addEventListener('click', () => window.print());"""

_STYLE = """
:root{--ink:#172e2a;--green:#123f36;--red:#ac381e;--paper:#fffbf2;--line:#d3ccba;--muted:#5a625a;
--serif:"Songti SC","STSong","Songti TC","Noto Serif CJK SC",serif;--mono:ui-monospace,"SFMono-Regular",Menlo,monospace}
*{box-sizing:border-box;min-width:0}
[hidden]{display:none!important}
html{background:#ece9de;color:var(--ink)}
body{margin:0;font:15px/1.65 -apple-system,"PingFang SC","Microsoft Yahei",sans-serif;overflow-wrap:anywhere}
h1,h2,h3,h4,p,figure,pre{margin:0}
h1,h2,h3,.brand{font:900 25px/1.25 var(--serif);color:var(--green)}
em,i{font-style:normal}
button,a{font:inherit;color:inherit;cursor:pointer;text-decoration:none}
button{border:0;background:none;padding:0}
button:disabled{opacity:.6;cursor:default}
button:focus-visible,a:focus-visible,summary:focus-visible{outline:3px solid #dc8941;outline-offset:3px}
button:hover,a:hover,summary:hover{color:var(--red)}
main{width:min(1160px,96%);margin:30px auto 90px}
.cover,article{background:var(--paper);box-shadow:0 2px 20px #241e0c0c,0 1px 1px #35231718}
.cover{padding:0 4.5% 35px}
.hero,.stats{margin:0 -4.945%}
.hero{position:relative;isolation:isolate;overflow:hidden;background:#fbefd6;padding:32px 4.5% 29px}
.hero svg{position:absolute;right:0;bottom:0;width:62%;height:100%;z-index:-1}
.brand{display:flex;align-items:center;gap:9px;font-size:24px;letter-spacing:2px}
.brand span{font-size:20px;line-height:1;color:var(--paper);padding:5px 4px 5px 6px;background:var(--red);border-radius:6px;outline:1px solid var(--red);outline-offset:2px;transform:rotate(-6deg)}
.brand small,time,.cap,.entry i{font:600 11px/1.5 var(--mono);letter-spacing:.1em}
.brand small{margin-left:7px}
h1{font-size:clamp(50px,6.2vw,74px);letter-spacing:-.04em;margin:22px 0 10px}
em,.red,.issue{color:var(--red)}
.green{color:var(--green)}
.hero h2{max-width:47%;font-size:clamp(19px,2.4vw,25px)}
time{display:block;margin-top:14px;color:#6e5c43}
.stats,.catalog,.spread{display:grid}
.stats{background:var(--green);color:var(--paper);grid-template-columns:repeat(4,1fr);padding:19px 2%}
.stats p{display:flex;align-items:center;justify-content:center;font-size:14px;gap:13px;font-weight:600;border-right:1px solid #ffffff4f}
.stats p:last-child{border-right:0}
strong{font:500 32px/1.1 Georgia,serif;font-variant-numeric:tabular-nums;color:#fbd189}
.intro{margin:24px 0 32px;font-size:14px;color:var(--muted)}
.intro b{color:var(--red)}
.tallies{padding-top:5px;color:var(--green);font-weight:600}
.publication{--tone:var(--green);display:grid;grid-template-columns:8.2em 1fr;gap:16px;align-items:center;border-block:1px solid var(--line);padding:14px 16px;margin:0 0 20px;background:#f0f2e9}
.publication.stop{--tone:var(--red);background:#fff1e3}
.publication.verify{--tone:#805121;background:#f9f0dc}
.publication.pending{--tone:var(--muted);background:#f6f5ed}
.publication span{font-size:13px;color:var(--tone);border-right:1px solid var(--line)}
.publication span b{display:block;font:900 20px/1.3 var(--serif);margin-top:4px}
.publication h4{color:var(--tone);font-size:16px}
.publication p{margin-top:3px;font-size:14px}
.score{display:grid;grid-template-columns:7.2em 1fr;gap:10px}
.score b{font-variant-numeric:tabular-nums}
.score+p{margin-top:3px}
.remaining{font-size:14px;margin:15px 0}
.remaining p{margin:8px 0}
.remaining li{margin-bottom:6px}
dialog>div:first-child span{font-size:13px;font-weight:600;align-self:center}
.intro p+p{margin-top:3px}
#index,article{scroll-margin-top:18px}
.tools,.cap,header,.material h4,.proof h3,.sources h3,.digest{display:flex;align-items:center;justify-content:space-between;gap:15px}
.tools h2{font-size:30px}
#print{font-size:14px;font-weight:600;color:var(--paper);background:var(--green);padding:9px 18px;border-radius:30px}
#print:hover{background:#2b5a50}
nav{display:flex;flex-wrap:wrap;gap:9px;margin:19px 0 15px}
nav button{border:1px solid var(--line);padding:7px 14px;border-radius:30px;font-size:14px}
nav span{display:inline-block;font-family:var(--mono);margin-left:9px;font-size:12px}
nav button[aria-pressed=true]{background:var(--red);border-color:var(--red);color:white}
#selection,.intro,#empty,.footnote,.refs,.sub,.copy,.record,footer,figcaption,header p,.cap{color:var(--muted)}
#selection{font-size:13px;border-top:1px solid var(--line);padding:10px 0}
#empty{padding:22px 0;text-align:center}
.catalog{grid-template-columns:repeat(4,minmax(0,1fr));gap:26px 22px;margin:6px 0 28px}
.entry{position:relative}
img{display:block;width:100%;object-fit:contain;background:#f6f0e3}
.entry img{height:auto;aspect-ratio:1.49;margin-bottom:9px;outline:1px solid #a9946625;outline-offset:-1px}
.entry i{background:var(--green);color:#fff3d7;display:inline-block;font-size:13px;letter-spacing:.03em;padding:4px 9px}
.entry img+i{float:right;margin:1px 0 2px 5px;padding:2px 7px}
.entry b,.entry small{display:block}
.entry b{font:900 18px/1.4 var(--serif);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.entry small{clear:both;font-size:13px;color:var(--muted);margin-top:2px}
.entry:hover b,.entry:focus-visible b,.entry small.red{color:var(--red)}
.entry small.green{color:var(--green)}
.entry small.red{font-weight:600}
header p span{white-space:nowrap}
.entry:hover i{background:var(--red)}
.text-only .catalog{grid-template-columns:repeat(2,minmax(0,1fr));row-gap:0}
.text-only .entry{display:flex;align-items:flex-start;gap:12px;padding:15px 0;border-top:1px solid var(--line)}
.footnote{padding-top:17px;border-top:1px solid var(--line)}
.footnote,.refs{font-size:12px}
article{padding:30px 5% 36px;margin-top:38px}
.cap{font-size:12px;border-bottom:2px solid var(--green);padding-bottom:12px}
.cap a{white-space:nowrap;font-family:inherit;flex:none;color:var(--red)}
header{justify-content:flex-start;padding:25px 0}
header h2{font-size:32px}
header i{flex:none;font:500 56px/1 Georgia,serif;color:var(--red);padding-right:15px;border-right:1px solid var(--line)}
header p,figcaption{font-size:13px;margin-top:7px}
.spread{grid-template-columns:1.25fr 1fr;gap:4%;align-items:start}
figure img{height:auto;max-height:480px}
figcaption{font-family:var(--mono);font-size:12px}
.proof,.sources{border-top:1px solid var(--line);padding:15px 0}
.proof h3,.sources h3{font-size:21px}
.proof h3 b,.sources h3 b{font:600 15px -apple-system,"PingFang SC",sans-serif}
.proof p,.material p{margin-top:7px}
.quote{font:700 18px/1.6 var(--serif);padding:7px 12px;border-left:3px solid var(--red);background:#f9edda;white-space:pre-line}
.quote small{font:13px -apple-system,sans-serif;color:var(--red);margin-right:10px}
.sub,.record,summary,.proof p:not(.quote){font-size:14px}
summary{cursor:pointer;color:#22654f;margin-top:4px}
pre{white-space:pre-wrap;font:12px/1.5 var(--mono);background:#f4efe3;padding:10px;overflow-wrap:anywhere}
.copy{padding-top:10px;border-top:1px solid var(--line)}
aside{margin-top:20px;background:#f8ecda;padding:12px 18px;border-left:3px solid var(--red);color:#80351d}
.layers{margin-top:23px}
.origin{padding:15px 18px;background:#eef1e5;border-left:3px solid var(--green)}
.origin.caution{background:#f8ecda;border-color:var(--red)}
.origin h3{display:flex;gap:8px 14px;align-items:baseline;flex-wrap:wrap;font-size:21px}
.origin small{color:var(--muted);font:12px/1.5 var(--mono);margin-left:auto}
.origin p{margin-top:5px;font-size:14px}
.origin .red{display:block}
.signal{display:grid;grid-template-columns:10em 1fr;gap:12px;align-items:baseline;border-bottom:1px solid var(--line);padding:10px 4px;font-size:14px}
.signal h4{color:var(--green)}
.signal p{color:var(--muted)}
.signal b{color:var(--ink)}
.sources{margin-top:25px;border-top:2px solid var(--green)}
.material{border-top:1px solid var(--line);padding:15px 0;margin-top:15px}
.material h4{font-size:16px;justify-content:flex-start;align-items:baseline}
.material h4 i{font:13px/1 var(--mono);color:var(--red)}
.material h4 b{font-size:14px;margin-left:auto;flex:none;max-width:45%}
.material p,.unfilled{font-size:14px;white-space:pre-line}
.material p span{display:inline-block;color:var(--muted);min-width:95px;padding-right:10px}
.issue{font-weight:600}
.unfilled{margin-top:12px}
footer{border-top:1px solid var(--line);padding-top:13px;font-size:12px}
.digest{justify-content:flex-start;gap:12px;margin:4px 0}
code{font:12px/1.5 var(--mono);word-break:break-all}
footer p{margin-top:10px}
.text-only .spread{display:block}
figure img,.enlarge{cursor:zoom-in}
.enlarge{font-family:sans-serif;color:var(--red)}
figcaption{display:flex;flex-wrap:wrap;justify-content:space-between;gap:6px}
dialog{padding:0;max-width:min(92vw,1260px);width:92vw;max-height:95vh;border:0;background:var(--paper)}
dialog::backdrop{background:#102b24df}
dialog>div:first-child{display:flex;justify-content:space-between;padding:11px 20px}
dialog button{font-size:15px;color:var(--green);font-weight:600;min-height:32px}
.surface{max-height:calc(90vh - 60px);overflow:auto;overscroll-behavior:contain}
.surface.actual img{width:auto;max-width:none;margin:auto}
@media screen and (min-width:921px){
  .illustrated .catalog.compact:not(.quartet){grid-template-columns:repeat(3,minmax(0,1fr))}
}
@media screen and (max-width:920px){
  .catalog{grid-template-columns:repeat(3,minmax(0,1fr))}
  .hero svg{width:57%}
  .stats p{flex-direction:column;gap:6px}
  .spread{grid-template-columns:1fr 1fr}
  .digest{display:block}
  code{display:block;margin:4px 0}
}
@media screen and (max-width:680px){
  body{font-size:14px}
  main{margin:0 auto 34px;width:100%}
  .hero{padding-top:24px;padding-bottom:145px}
  .hero svg{width:94%;height:151px}
  .hero h2{max-width:100%}
  .brand{font-size:20px}.brand small,time{font-size:10px}
  h1{font-size:clamp(41px,11.5vw,58px);margin:19px 0 9px}
  time{margin-top:8px}
  .stats{padding:14px 1%}
  .stats p{font-size:11px}
  strong{font-size:27px}
  .intro{margin:17px 0 23px;font-size:13px}
  header p{font-size:12px}
  .tools h2{font-size:23px}
  #print{font-size:13px;padding:9px 13px}
  nav{gap:7px;margin-top:14px}
  nav button{font-size:13px;padding:8px 11px}
  nav span{margin-left:5px}
  .catalog{grid-template-columns:repeat(2,minmax(0,1fr));gap:21px 14px}
  .entry b{font-size:16px}
  .entry small{font-size:11px}
  .entry i,.entry img+i{font-size:11px;padding:2px 5px}
  .text-only .catalog{grid-template-columns:1fr}
  .spread{display:block}
  article{margin-top:18px;padding:24px 5%}
  header{padding:17px 0}
  header i{font-size:38px}
  header h2{font-size:22px}
  .cap{font-size:11px}
  figure{margin-bottom:14px}
  .proof h3,.sources h3,.origin h3{font-size:18px}
  .origin small{margin-left:0;font-size:11px}
  .signal{grid-template-columns:1fr;gap:3px}
  .signal h4{color:var(--red)}
  .material p span{min-width:78px}
  .publication{grid-template-columns:1fr;gap:8px;padding:12px}
  .publication span{border:0;display:flex;align-items:baseline;gap:12px}
  .publication span b{font-size:18px;margin:0}
  .score{grid-template-columns:6.8em 1fr;gap:5px}
  .score+p{margin-top:6px}
  dialog>div:first-child{padding:8px 10px}
  dialog>div:first-child span{font-size:12px}
}
@page{size:A4;margin:14mm 14mm 13mm}
@media print{
  *{print-color-adjust:exact;-webkit-print-color-adjust:exact}
  html,body,.cover,article{background:white;box-shadow:none}
  body{font-size:10pt;line-height:1.5}
  main{margin:0;width:100%}
  .cover,article{margin:0;padding:0}
  nav,#print,.cap a,details,dialog,.enlarge{display:none}
  .hero,.stats{margin:0}
  .hero{padding:5mm 6mm}
  .brand{font-size:14pt}
  .brand span{font-size:9pt}
  .brand small,time{font-size:7.2pt}
  h1{font-size:29pt;margin:3mm 0 1mm}
  .hero h2{font-size:13pt}
  time{margin-top:2mm}
  .stats{padding:3mm 0}
  .stats p{font-size:9pt;gap:2mm}
  strong{font-size:16pt}
  .intro{font-size:8.8pt;margin:3mm 0}
  .tools,#selection{display:inline-block}
  .tools h2{font-size:13pt}
  #selection{font-size:9pt;margin-left:3mm;border:0;padding:0}
  .catalog{grid-template-columns:repeat(5,minmax(0,1fr));gap:2.7mm 3mm;margin:3mm 0}
  .illustrated .catalog.compact{grid-template-columns:repeat(3,minmax(0,1fr));gap:5mm 4mm}
  .compact .entry img{height:39mm}
  .illustrated .catalog.quartet{grid-template-columns:repeat(2,minmax(0,1fr))}
  .quartet .entry img{height:48mm}
  .compact .entry b{font-size:10pt;white-space:normal;overflow:visible}
  .compact .entry small{font-size:8pt}
  .entry{break-inside:avoid}
  .entry img{height:18.6mm;aspect-ratio:auto;margin-bottom:1mm}
  .entry i{font-size:7pt;padding:.5mm 1.2mm}
  .entry img+i{margin:0 0 0 1mm;padding:.35mm .8mm}
  .entry b{font:700 9pt/1.27 var(--serif)}
  .entry small{font-size:7pt;margin-top:.25mm}
  .text-only .entry{padding:1.65mm 0;gap:2mm}
  .text-only .entry small{display:inline;font-size:7.8pt}
  .text-only .entry small+small::before{content:"　 /　"}
  .text-only .entry b{font-size:10pt}
  .footnote,.refs{font-size:8pt}
  .footnote{padding-top:2mm}
  article{break-before:page}
  .cap{padding:2mm 0 3mm;font-size:9pt}
  header{padding:5mm 0;break-inside:avoid}
  header i{font-size:35pt}
  header h2{font-size:19pt}
  header p,figcaption{font-size:8.3pt}
  .spread{grid-template-columns:1fr 1fr;gap:5mm}
  figure{break-inside:avoid}
  figure img{max-height:88mm}
  .proof,.sources{padding:3mm 0}
  .proof h3,.sources h3{font-size:13pt;break-after:avoid}
  .proof h3 b,.sources h3 b,.material h4 b{font-size:10pt}
  .proof p,.material p{margin-top:1.2mm}
  .quote{font-size:11pt}
  .quote small{font-size:9pt}
  .sub,.record,.proof p:not(.quote),.material p,.unfilled{font-size:9.5pt}
  aside{margin-top:4mm;padding:3mm 4mm;break-inside:avoid}
  .sources{margin-top:5mm}
  .material{break-inside:avoid;padding:2mm 0;margin-top:2mm}
  .material h4{font-size:11pt}
  footer{break-inside:avoid;padding-top:1.8mm;font-size:8.5pt}
  .digest{margin:1mm 0}
  code{font-size:8pt}
  .publication{break-inside:avoid;grid-template-columns:28mm 1fr;padding:2mm 3mm;gap:3mm;margin-bottom:3mm}
  .publication span,.publication p{font-size:8.8pt;line-height:1.35}
  .publication span b{font-size:11pt;margin-top:.7mm}
  .publication h4{font-size:10pt}
  .publication p{margin-top:.8mm}
  .expanded header{padding:3mm 0}
  .score{grid-template-columns:19mm 1fr;gap:2mm}
  .score+p{margin-top:.35mm}
  .tallies{padding:0}
  .expanded figure img{max-height:64mm}
  .expanded .proof{padding:2mm 0}
  .expanded .layers{margin-top:3mm}
  .expanded .origin{padding:2.2mm 3.2mm;break-inside:avoid}
  .expanded .origin h3{font-size:12pt}
  .expanded .origin small{font-size:8pt}
  .expanded .origin p{font-size:9pt;line-height:1.4;margin-top:1mm}
  .expanded .signal{font-size:8.8pt;line-height:1.35;padding:1.25mm .5mm;gap:2.5mm;break-inside:avoid}
  .expanded .signal h4{font-size:9pt}
  .expanded aside{margin-top:2mm;padding:2mm 3mm;font-size:9pt}
  .expanded .sources{margin-top:3mm;padding:2mm 0}
  .expanded .material{margin-top:1.5mm;padding:1.5mm 0}
  .expanded .material p{font-size:9pt;line-height:1.4;margin-top:.75mm}
}
"""
