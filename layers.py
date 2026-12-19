"""Five independent checks. Local inference never invokes the optional remote verifier."""

import base64
import hashlib
import http.client
import json
import math
import os
from pathlib import Path
import secrets
import ssl
import sys
from datetime import datetime

RUNTIME = Path(
    os.environ.get(
        "YZ_RUNTIME", Path.home() / "Library/Application Support/SAIG-Yinzheng/runtime-3.0"
    )
)
if (RUNTIME / "cert/lib").is_dir():
    sys.path.insert(0, str(RUNTIME / "cert/lib"))
os.environ.setdefault("YZ_MODEL_DIR", str(RUNTIME / "weights"))
os.environ.setdefault("YZ_C2PA_ROOTS", str(RUNTIME / "cert/c2pa-trust-list.pem"))
import credentials
import detector
import watermark


def now():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def check(path):
    ans = {"ts": now(), "state": "ready"}
    if Path(path).suffix.lower() in ('.heic','.heif','.webp'):
        reason="扩展格式仅核对原件文字及可读取的元数据。该层未检测，不等于阴性。"
        for k in ("certificate","watermark","model"):
            ans[k]=dict(state="unavailable",message=reason)
        ans["state"]="partial"
        return ans
    for name, component in [
        ("certificate", credentials),
        ("watermark", watermark),
        ("model", detector),
    ]:
        try:
            ans[name] = component.detect(path)
        except Exception:
            ans[name] = {"state": "error", "message": "本机检查失败，请检查组件和输入格式。"}
        if ans[name]["state"] in ("error", "unavailable"):
            ans["state"] = "partial"
    if (ans["model"].get("second") or {}).get("state") in ("error","unavailable"):ans["state"]="partial"
    return ans


def grade(r, sig):
    cert = sig["certificate"]
    wm = sig["watermark"]
    sid = sig["synthid"]
    raw = r["ocr"]["status"]
    shown = r.get("review") or raw
    xmp = bool(r["meta"].get("records"))
    score = sig["model"].get("score")

    def out(kind, title, detail):
        return dict(
            kind=kind,
            title=title,
            detail=detail,
            alert=kind in ("generated", "edited", "signal", "declared") and shown != "yes",
        )

    if cert.get("state") == "trusted" and cert.get("creation") in ("generated", "edited"):
        flag = cert["creation"]
        title = "可信 AI 生成声明" if flag == "generated" else "可信 AI 编辑声明"
        if shown == "no":
            detail = "原件有可信签名，画面未检出明确的 AI 文字。请优先核对发布版本的可见标识。"
        elif shown == "yes":
            detail = "可信签名与画面中的 AI 声明可以相互印证。仍需核对用语、位置和素材许可。"
        else:
            detail = "原件有可信签名，画面声明尚未确认，请放大复核。"
        if not xmp:
            detail += " 原件未读到国内 AIGC 字段。"
        return out(flag, title, detail)
    if cert.get("state") == "invalid":
        return out(
            "conflict",
            "凭证异常，需复核",
            "凭证或内容绑定未通过验证。请向制作方核对原件，勿据此判断真伪。",
        )
    if wm.get("state") == "detected" or sid.get("state") == "detected":
        return out(
            "signal", "有水印线索", "已命中公开标记或有 SynthID 检出记录，需核实生成或编辑历史。"
        )
    if xmp or shown == "yes":
        return out(
            "declared",
            "有标识，来源待核",
            "文字或文件内有声明，尚无可信的 AI 生成或编辑签名。请核实制作记录。",
        )
    second=(sig['model'].get('second') or {}).get('score')
    if score is not None and second is not None and ((score>=.5)!=(second>=.5) or abs(score-second)>=.35):
        return out("unknown","模型分歧，需复核","两个鉴别器的结论或分数相差较大。先看拍摄、制作和授权记录，不按平均分定性。")
    if score is not None and score >= 0.5:
        return out(
            "unknown",
            "模型提示复核",
            "缺少可确认来源的签名或水印。模型倾向生成类，可能误判摄影作品，优先查原片与出处。",
        )
    if sig["state"] == "pending":
        return out("unknown", "等待检查", "待本机检查完成后查看结果。")
    return out(
        "unknown",
        "来源未确认",
        "没有足以确认生成方式的证据。不能据此标为实拍，请查看原片与提供方记录。",
    )


def combine(row, result, online):
    result = dict(result or {"state": "pending", "ts": ""})
    for key in ("certificate", "model", "watermark"):
        result.setdefault(key, {"state": "pending", "message": "尚未检查"})
    result["synthid"] = online or dict(state="unchecked", via="", checked_at="")
    if row["ocr"]["status"] == "error" and result["state"] == "ready":
        result["state"] = "partial"
    result["verdict"] = grade(row, result)
    return result


def parse_provider(response):
    checks = response.get("results") if type(response) is dict else None
    if not isinstance(checks, list):
        raise ValueError("服务未返回有效结果。")
    results = [k for k in checks if type(k) is dict and k.get("type") == "synthid"]
    if len(results) != 1 or results[0].get("outcome") not in ("detected", "not_detected"):
        raise ValueError("没有获得明确的 SynthID 结论，未记作阴性。")
    signal = results[0]
    return {
        "state": signal["outcome"],
        "via": "api",
        "checked_at": now(),
        "model": str(signal.get("model") or "")[:128],
        "generated_at": str(signal.get("generated_at") or "")[:64],
    }


def request_api(data, fmt):
    """Only this call transmits bytes. Fixed HTTPS endpoint and no redirect following."""
    key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not key:
        raise ValueError("未设置 OPENAI_API_KEY。可在官网逐张核验并登记。")
    if fmt not in ("jpeg", "png","webp"):
        raise ValueError("仅允许 PNG、JPEG 或 WebP。")
    boundary = secrets.token_hex(30)
    body = (
        f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="art.{fmt}"\r\nContent-Type: image/{fmt}\r\n\r\n'.encode()
        + data
        + f"\r\n--{boundary}--\r\n".encode()
    )
    conn = http.client.HTTPSConnection(
        "api.openai.com", 443, context=ssl.create_default_context(), timeout=55
    )
    try:
        conn.request(
            "POST",
            "/v1/content_provenance_checks",
            body,
            {
                "Content-Type": f"multipart/form-data; boundary={boundary}",
                "Authorization": "Bearer " + key,
            },
        )
        res = conn.getresponse()
        if res.status != 200:
            raise ValueError(f"官方接口返回 HTTP {res.status}，未覆盖上次记录。")
        doc = json.loads(res.read(1024 * 1024))
    except (OSError, http.client.HTTPException, json.JSONDecodeError, UnicodeError):
        raise ValueError("官网核验超时或响应异常，未覆盖上次记录。") from None
    finally:
        conn.close()
    return parse_provider(doc)


def require(cond, msg):
    if not cond:
        raise ValueError(msg)


def provider(db, audit, d):
    """Store operator transcriptions separately from API results. Bind to the exact file."""
    require(isinstance(d, dict) and type(d.get("id")) is int, "请选中单张原件。")
    with db() as c:
        r = c.execute(
            "SELECT batch,name,digest,original,meta FROM works WHERE id=?", (d["id"],)
        ).fetchone()
    require(
        r and d.get("digest") == r["digest"] == hashlib.sha256(r["original"]).hexdigest(),
        "原件与登记不匹配。",
    )
    picture = None
    if d.get("via") == "api":
        require(d.get("consent") is True, "请逐张确认发送原件给 OpenAI。")
        info = request_api(r["original"], json.loads(r["meta"])["format"])
    elif d.get("via") == "web":
        require(
            d.get("confirmed") is True and d.get("state") in ("detected", "not_detected"),
            "请核对官网详情后再登记。",
        )
        info = {"via": "web", "state": d["state"], "checked_at": now()}
        if d.get("proof"):
            try:
                picture = base64.b64decode(d["proof"], validate=True)
            except Exception:
                raise ValueError("截图编码无效") from None
            require(len(picture) <= 3 * 1024 * 1024, "凭据截图限 3 MiB。")
            import metadata

            parsed = metadata.inspect_image(picture)
            require(
                parsed.get("format") == "png"
                and parsed.get("state") != "invalid"
                and parsed["width"] * parsed["height"] <= 20000000,
                "请使用有效的 PNG 结果截图。",
            )
            info["proof"] = hashlib.sha256(picture).hexdigest()
    elif d.get("via") == "clear":
        info = {"via": "", "state": "unchecked", "checked_at": now()}
    else:
        raise ValueError("未知核验渠道。")
    info["digest"] = r["digest"]
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        c.execute(
            "INSERT INTO provider_v3(digest,result,proof) VALUES (?,?,?)",
            (r["digest"], json.dumps(info, ensure_ascii=False), picture),
        )
        source = {"web": "官网人工登记", "api": "官方接口", "": "撤销当前引用"}[info["via"]]
        audit(
            c,
            r["batch"],
            "SynthID",
            r["name"]
            + " · "
            + source
            + " · "
            + {"detected": "检出", "not_detected": "未检出", "unchecked": "待查"}[info["state"]],
        )
    return {"ok": True}


def as_csv(r):
    l = r["layers"]
    c, w, s, m = l["certificate"], l["watermark"], l["synthid"], l["model"]
    return [
        l["state"],
        l["verdict"]["title"],
        l["verdict"]["detail"],
        c["state"],
        c.get("signer", ""),
        c.get("creation", ""),
        c.get("tool", ""),
        c.get("timestamp_trusted", ""),
        w["state"],
        w.get("marker", ""),
        s["state"],
        s.get("via", ""),
        s.get("checked_at", ""),
        m["state"],
        round(m["score"] * 100, 2) if m.get("score") is not None else "",
        m.get("model", ""),
        m.get("revision", ""),
    ]
