"""印证 · C2PA 嵌入凭证只读校验。运行时不下载证书、凭证或工具。"""
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import re
import ssl

import metadata


SDK_VERSION = "0.39.2"
CORE_VERSION = "0.92.9"
TRUST_COMMIT = "c68494b5954bcd19ec528d092377665ae9f62879"
TRUST_SHA256 = "62673a9e68e30f953eda65b4171e980ee111e1f12385989b1230fdfe787bfae8"
TRUST_URL = ("https://raw.githubusercontent.com/c2pa-org/conformance-public/"
             + TRUST_COMMIT + "/trust-list/C2PA-TRUST-LIST.pem")
MAX_PEM = 1024 * 1024
_MAX_IMAGE = 20 * 1024 * 1024
_IPTC = ("http://cv.iptc.org/newscodes/digitalsourcetype/",
         "https://cv.iptc.org/newscodes/digitalsourcetype/")
_AI_EDIT = {"trainedAlgorithmicMedia", "compositeWithTrainedAlgorithmicMedia", "compositeSynthetic"}


def validated_roots(data):
    """固定已核对的签名信任列表。拒绝追加根、网页响应和截断的文件。"""
    if not data or len(data) > MAX_PEM:
        raise ValueError("信任文件大小不符")
    pem = data.decode("utf-8")
    blocks = re.findall(r"-----BEGIN CERTIFICATE-----\s*([A-Za-z0-9+/=\s]+?)\s*-----END CERTIFICATE-----", pem)
    if len(blocks) != 34 or pem.count("-----BEGIN ") != len(blocks):
        raise ValueError("官方信任文件格式或证书数不符")
    if hashlib.sha256(data).hexdigest() != TRUST_SHA256:
        raise ValueError("信任文件与已核验的官方快照不符")
    # 仅用于逐张解析 PEM 证书，不把操作系统 TLS 根证书传给 C2PA。
    parser = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    for block in blocks:
        der = base64.b64decode("".join(block.split()), validate=True)
        parser.load_verify_locations(cadata=der)
    return pem


def _settings(pem):
    return {
        "trust": {"trust_anchors": pem},
        "core": {
            "allowed_network_hosts": [],
            "allow_redirects": False,
            "decode_identity_assertions": False,
        },
        "verify": {
            "verify_after_reading": True,
            "verify_trust": True,
            "verify_timestamp_trust": True,
            "remote_manifest_fetch": False,
            "ocsp_fetch": False,
            "ocsp_fetch_should_override": False,
        },
    }


def _engine():
    import c2pa
    if c2pa.__version__ != SDK_VERSION or c2pa.sdk_version() != CORE_VERSION:
        raise RuntimeError("验证组件版本与已测试版本不一致")
    path = os.environ.get("YZ_C2PA_ROOTS", "")
    if not path:
        raise ValueError("未配置官方信任列表")
    with Path(path).expanduser().open("rb") as f:
        settings = _settings(validated_roots(f.read(MAX_PEM + 1)))
    return c2pa, c2pa.Context.from_dict(settings)


def _result(state, message, **values):
    result = dict(state=state, creation="unknown", signer="", tool="", tool_version="",
                  issuer="", source_type="", action="", timestamp_trusted=None,
                  message=message, codes=[], sdk_version="", core_version="", trust_sha256="")
    if state != "unavailable":
        result.update(sdk_version=SDK_VERSION, core_version=CORE_VERSION, trust_sha256=TRUST_SHA256)
    result.update(values)
    return result


def _text(s, limit=160):
    if not isinstance(s, str):
        return ""
    return "".join(x for x in s[:limit] if x.isprintable()).strip()


def _actions(manifest):
    """只解释当前签名的动作。来源字段必须来自对应动作，不能靠工具名猜测。"""
    entries = []
    for assertion in manifest.get("assertions") or []:
        if not isinstance(assertion, dict) or assertion.get("label") not in (
            "c2pa.actions", "c2pa.actions.v1", "c2pa.actions.v2"
        ):
            continue
        data = assertion.get("data")
        if not isinstance(data, dict):
            continue
        for item in data.get("actions") or []:
            if not isinstance(item, dict) or not isinstance(item.get("action"), str):
                continue
            action = item["action"]
            uri = item.get("digitalSourceType")
            source = uri if isinstance(uri, str) and uri.startswith(_IPTC) else ""
            term = source.split("/", 5)[-1] if source else ""
            if action == "c2pa.created" and term == "trainedAlgorithmicMedia":
                mode = "generated"
            elif action in ("c2pa.edited", "c2pa.placed") and term in _AI_EDIT:
                mode = "edited"
            else:
                mode = "other"
            agent = item.get("softwareAgent") or {}
            name = _text(agent.get("name")) if isinstance(agent, dict) else _text(agent)
            version = _text(agent.get("version")) if isinstance(agent, dict) else ""
            entries.append(dict(creation=mode, tool=name, tool_version=version,
                                action=_text(action), source_type=_text(source, 256)))
    if not entries:
        return {}
    # 同一活动清单既注明生成又列编辑时，保留生成来源和编辑提示。
    primary = max(entries, key=lambda x: {"generated": 3, "edited": 2, "other": 1}[x["creation"]])
    primary["ai_edit_recorded"] = any(x["creation"] == "edited" for x in entries)
    return primary


def _codes(entries):
    return {x["code"] for x in entries or []
            if isinstance(x, dict) and isinstance(x.get("code"), str)}


def _interpret(report, state, embedded):
    if not embedded:
        return _result("error", "凭证未内嵌，离线模式不获取外部清单。")
    active = report.get("active_manifest")
    manifest = (report.get("manifests") or {}).get(active)
    validation = (report.get("validation_results") or {}).get("activeManifest")
    if not active or not isinstance(manifest, dict) or not isinstance(validation, dict):
        return _result("invalid", "活动清单或验证记录不完整，暂不能确认签名。")
    success = _codes(validation.get("success"))
    failed = _codes(validation.get("failure")) | _codes(report.get("validation_status"))
    info = _codes(validation.get("informational"))
    codes = sorted(_text(s, 100) for s in success | failed | info)[:40]
    if (state not in ("Trusted", "Valid") or report.get("validation_state") != state
            or failed - {"signingCredential.untrusted"} or
            (validation.get("failure") and not failed)):
        return _result("invalid", "凭证校验未通过，需核对原始文件和签名记录。", codes=codes)
    if state == "Valid" or "signingCredential.untrusted" in failed:
        return _result("untrusted", "凭证存在，当前签名未由所用的官方信任列表确认。", codes=codes)
    if not ({"signingCredential.trusted", "claimSignature.validated"} <= success
            and success & {"assertion.dataHash.match", "assertion.boxesHash.match"}):
        return _result("invalid", "缺少签名、证书信任或文件绑定的成功记录。", codes=codes)
    signature = manifest.get("signature_info") or {}
    fields = _actions(manifest)
    ts_bad = any(code.startswith("timeStamp.") and code not in ("timeStamp.validated", "timeStamp.trusted")
                 for code in info | failed)
    if ts_bad:
        stamp, extra = False, "时间戳信任未通过，不能据此确认签署时间。"
    elif {"timeStamp.trusted", "timeStamp.validated"} <= success:
        stamp, extra = True, "时间戳信任校验通过。"
    else:
        stamp, extra = None, "无可确认的可信时间戳。"
    explanation = {
        "generated": "活动清单记录 AI 生成。",
        "edited": "活动清单记录含生成式 AI 的编辑或置入。",
    }.get(fields.get("creation"), "没有可判定 AI 生成或编辑的动作。")
    return _result("trusted", "嵌入签名及文件绑定已验证。" + explanation + extra,
                   signer=_text(signature.get("common_name")) or _text(signature.get("issuer")),
                   issuer=_text(signature.get("issuer")), timestamp_trusted=stamp,
                   codes=codes, **fields)


def detect(path):
    """只读内存快照。无配置、未发现、签名未受信和签名损坏分开报告。"""
    try:
        sdk, context = _engine()
    except Exception:
        return _result("unavailable", "C2PA 未启用。请检查本地 SDK 版本和官方信任列表快照。")
    try:
        with context, Path(path).open("rb") as image:
            data = image.read(_MAX_IMAGE + 1)
            if not data or len(data) > _MAX_IMAGE:
                return _result("error", "仅检查 20 MiB 以内的 PNG 或 JPEG 原件。")
            meta = metadata.inspect_image(data)
            if meta["format"] not in ("jpeg", "png") or meta["state"] == "invalid":
                return _result("error", "图片格式不支持或结构异常，无法验证凭证。")
            mime = "image/" + meta["format"]
            with io.BytesIO(data) as stream, sdk.Reader(mime, stream, context=context) as reader:
                return _interpret(json.loads(reader.json()), reader.get_validation_state(),
                                  reader.is_embedded())
    except sdk.C2paError.ManifestNotFound:
        if b"caBX" in data and b"c2pa" in data or b"jumb" in data and b"c2pa" in data:
            return _result("invalid", "存在凭证容器线索，但未读到可验证的清单。")
        return _result("not_found", "未发现可读取的嵌入凭证，不能据此判断创作方式。")
    except sdk.C2paError.RemoteManifest:
        return _result("error", "仅发现外部凭证引用，离线模式未获取。")
    except (sdk.C2paError.Manifest, sdk.C2paError.Signature, sdk.C2paError.Verify,
            sdk.C2paError.Decoding, sdk.C2paError.Assertion):
        return _result("invalid", "凭证结构或签名校验异常，需复核原始文件。")
    except Exception:
        return _result("error", "本机凭证检查未完成，请核对文件及验证组件。")
