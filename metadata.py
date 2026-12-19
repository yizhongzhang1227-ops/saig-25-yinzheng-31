"""印证 · PNG/JPEG 无损标识读写。WebP/HEIC/HEIF 只读，调用本机 ImageIO。

依据 GB 45438—2025 §6.1 及附录 E、TC260-PG-20259A §6 和附录 B。
图片方案来源：全国网络安全标准化技术委员会秘书处。
仅为首次声明提供写入。对现有标识、签名、歧义结构只读，不做来源认证。
"""

import json
import re
import struct
import zlib
from xml.parsers import expat
from xml.sax.saxutils import escape

import formats

_PNG = b"\x89PNG\r\n\x1a\n"
_PX = b"XML:com.adobe.xmp\0\0\0\0\0"
_JX = b"http://ns.adobe.com/xap/1.0/\0"
_LEGACY = b"XMP\0://ns.adobe.com/xap/1.0/\0"
_TC = "http://www.tc260.org.cn/ns/AIGC/1.0/"
_RDF = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
_LIMIT = 1024 * 1024
_FIELDS = (
    "Label",
    "ContentProducer",
    "ProduceID",
    "ReservedCode1",
    "ContentPropagator",
    "PropagateID",
    "ReservedCode2",
)


def _check(ok, msg="图片或元数据结构异常，已停止写入"):
    if not ok:
        raise ValueError(msg)


def _chunk(tag, payload):
    return (
        struct.pack(">I", len(payload))
        + tag
        + payload
        + struct.pack(">I", zlib.crc32(tag + payload))
    )


def _inflate(payload):
    # 不解压超出限额的 PNG 文本块。
    stream = zlib.decompressobj()
    text = stream.decompress(payload, _LIMIT + 1)
    _check(len(text) <= _LIMIT and stream.eof and not stream.unused_data, "压缩文本过大或不完整")
    return text


def _unique(pairs):
    result = dict(pairs)
    _check(len(result) == len(pairs), "重复 JSON 字段")
    return result


def _bad_number(_):
    raise ValueError("非法数值")


def _clean_text(data):
    try:
        return data.decode("utf-8-sig")
    except UnicodeError:
        return data.decode("latin1")


class _Reader:
    def __init__(self, data):
        self.data = data
        self.kind = "png" if data.startswith(_PNG) else ("jpeg" if data[:2] == b"\xff\xd8" else formats.identify(data))
        self.width = self.height = 0
        self.records, self.sources, self.alert = [], [], []
        self.meta_size = 0
        self.offset = self.end = 0
        self.xmp = b""
        self.rdf_end = 0
        self.packets = 0
        self.legacy = 0
        self.orientation = None

    def lock(self, message):
        if message not in self.alert:
            self.alert.append(message)

    def record(self, text, location):
        _check(len(self.records) < 32, "标识字段过多")
        text = text.strip("\0\ufeff \r\n\t")
        try:
            _check(len(text) <= 65536)
            entry = json.loads(text, object_pairs_hook=_unique, parse_constant=_bad_number)
            _check(isinstance(entry, dict))
            entry = entry.get("AIGC", entry)
            if isinstance(entry, str):
                entry = json.loads(entry, object_pairs_hook=_unique, parse_constant=_bad_number)
            _check(isinstance(entry, dict) and entry and len(entry) <= 64)
            _check(all(isinstance(x, (str, int, bool, type(None))) for x in entry.values()))
            json.dumps(entry, ensure_ascii=False).encode("utf-8")
            if (
                not all(isinstance(entry.get(k), str) for k in _FIELDS)
                or entry.get("Label") not in ("1", "2", "3")
                or not all(
                    entry.get(k)
                    for k in ("ContentProducer", "ProduceID", "ContentPropagator", "PropagateID")
                )
            ):
                self.lock("已有 AIGC 字段，部分值缺失或格式不规范")
        except (ValueError, RecursionError, UnicodeError):
            entry = {"raw": text[:4096] + ("…" if len(text) > 4096 else "")}
            self.lock("已有 AIGC 字段，内容无法完整解析")
        self.records.append(entry)
        self.sources.append(location)

    def text(self, key, text, source):
        if "aigc" in key.lower() or re.search(r'"AIGC"\s*:', text, re.I):
            self.record(text, source)
        elif re.search(r"ProduceID|ContentProducer|\bAIGC\b|\bc2pa\b", text, re.I):
            self.lock("其他元数据含既有来源线索")

    def xml(self, xml, start, end):
        # 返回 RDF 结尾原字节偏移，仅插入新属性，保留旧命名空间及其数据。
        self.packets += 1
        if self.packets > 1:
            self.lock("检测到多个 XMP 包")
        origin = {"png": "PNG iTXt · XMP", "jpeg": "JPEG APP1 · XMP", "legacy": "JPEG 旧 APP1 · XMP",
                  "webp": "WebP · XMP", "heic": "HEIC · XMP", "heif": "HEIF · XMP"}[self.kind]
        _check(len(xml) <= _LIMIT, "XMP 超过安全读取上限")
        parser = expat.ParserCreate(namespace_separator="|")
        stack, fields, endings = [], [], []
        nodes = 0
        prior = len(self.records)

        def forbid(*_):
            raise ValueError("XMP 含不支持的声明，禁止写入")

        def property_name(name):
            return "aigc" in name.split("|")[-1].lower()

        def begin(name, attrs):
            nonlocal nodes
            nodes += 1
            _check(len(stack) < 64 and nodes <= 20000, "XMP 结构过深或字段过多")
            stack.append(name)
            if property_name(name):
                fields.append((len(stack), []))
            for key, value in attrs.items():
                if property_name(key):
                    self.record(value, origin)

        def read(text):
            if fields:
                fields[-1][1].append(text)

        def finish(name):
            if name == _RDF + "|RDF":
                endings.append(parser.CurrentByteIndex)
            if fields and fields[-1][0] == len(stack):
                self.record("".join(fields.pop()[1]), origin)
            stack.pop()

        parser.StartDoctypeDeclHandler = parser.EntityDeclHandler = forbid
        parser.StartElementHandler = begin
        parser.CharacterDataHandler = read
        parser.EndElementHandler = finish
        parser.Parse(xml, True)
        raw = xml.replace(b"\0", b"").lower()
        if (
            b"c2pa" in raw
            or b"hasextendedxmp" in raw
            or b"jumbf" in raw
            or b"xmldsig" in raw
            or b"digitalsourcetype" in raw
            or b"trainedalgorithmicmedia" in raw
            or re.search(rb'<\?xpacket\s+end\s*=\s*["\']r', raw)
        ):
            self.lock("含内容凭证线索、扩展 XMP 或只读声明")
        if len(self.records) == prior and (
            b"aigc" in raw.replace(_TC.lower().encode(), b"") or b"contentproducer" in raw
        ):
            self.lock("XMP 含未能完整解析的标识")
        if (
            len(endings) != 1
            or xml[endings[0] : endings[0] + 2] != b"</"
            or b"\0" in xml
            or start is None
            or len(xml) > (63000 if self.kind == "jpeg" else _LIMIT - 4096)
        ):
            self.lock("现有 XMP 不适合安全追加")
        else:
            try:
                xml.decode("utf-8")
            except UnicodeError:
                self.lock("保留非 UTF-8 的 XMP")
            self.offset, self.end = start, end
            self.xmp, self.rdf_end = xml, endings[0]

    def exif(self, data):
        # EXIF UserComment (0x9286) 可能位于子 IFD。保留整段原始 EXIF。
        _check(data[:4] in (b"II*\0", b"MM\0*"), "EXIF 头异常")
        order = "little" if data[:2] == b"II" else "big"

        def number(pos, size=4):
            _check(pos + size <= len(data), "EXIF 长度异常")
            return int.from_bytes(data[pos : pos + size], order)

        pending, visited = [number(4)], set()
        before = len(self.records)
        while pending:
            off = pending.pop()
            if not off:
                continue
            _check(off >= 8 and off not in visited and len(visited) < 16, "EXIF 索引异常")
            visited.add(off)
            count = number(off, 2)
            _check(count <= 4096 and off + count * 12 + 2 <= len(data), "EXIF 索引越界")
            for i in range(count):
                pos = off + 2 + i * 12
                tag, size = number(pos, 2), number(pos + 4)
                if tag == 0x8769:
                    pending.append(number(pos + 8))
                if tag not in (0x9286, 0x010E, 0x02BC):
                    continue
                if tag == 0x02BC:
                    self.lock("EXIF 内嵌 XMP，保留原数据")
                start = pos + 8 if size <= 4 else number(pos + 8)
                _check(start + size <= len(data) and size <= _LIMIT, "EXIF 注释长度异常")
                value = data[start : start + size]
                if value.startswith(b"UNICODE\0"):
                    value = value[8:]
                    codec = (
                        "utf-16"
                        if value[:2] in (b"\xfe\xff", b"\xff\xfe")
                        else "utf-16-be"
                        if value[:1] == b"\0" or order == "big"
                        else "utf-16-le"
                    )
                    text = value.decode(codec, "replace")
                else:
                    text = _clean_text(value.removeprefix(b"ASCII\0\0\0"))
                self.text("", text, "EXIF · " + ("UserComment" if tag == 0x9286 else "文本"))
            next_ifd = off + count * 12 + 2
            if next_ifd + 4 <= len(data):
                pending.append(number(next_ifd))
        if len(self.records) == before and b"aigc" in data.replace(b"\0", b"").lower():
            self.lock("EXIF 含未能完整解析的标识")

    def png_text(self, tag, payload, start, end):
        key, sep, value = payload.partition(b"\0")
        _check(sep and 1 <= len(key) <= 79, "PNG 文本结构异常")
        if tag == b"zTXt":
            _check(value[:1] == b"\0")
            value = _inflate(value[1:])
        if tag == b"iTXt":
            _check(value[:2] in (b"\0\0", b"\1\0"))
            flag = value[0]
            _, _, value = value[2:].split(b"\0", 2)
            if flag:
                value = _inflate(value)
        self.meta_size += len(value)
        _check(self.meta_size <= 4 * _LIMIT, "元数据过大")
        if key.lower() == b"xml:com.adobe.xmp":
            ordinary = tag == b"iTXt" and payload.startswith(_PX)
            self.xml(value, start if ordinary else None, end)
        else:
            self.text(key.decode("latin1"), _clean_text(value), "PNG " + tag.decode("ascii"))

    def png(self):
        pos, n, seen = 8, 0, set()
        total = 0
        while pos < len(self.data):
            n += 1
            _check(n <= 65536 and pos + 12 <= len(self.data), "PNG 块不完整")
            length, tag = struct.unpack_from(">I4s", self.data, pos)
            end = pos + 12 + length
            _check(end <= len(self.data) and re.fullmatch(rb"[A-Za-z]{4}", tag))
            crc = struct.unpack_from(">I", self.data, end - 4)[0]
            _check(crc == zlib.crc32(memoryview(self.data)[pos + 4 : end - 4]), "PNG 块校验未通过")
            if n == 1:
                _check(tag == b"IHDR" and length == 13)
                self.width, self.height, bits, color, comp, filt, lace = struct.unpack_from(
                    ">IIBBBBB", self.data, pos + 8
                )
                _check(
                    self.width
                    and self.height
                    and comp == filt == 0
                    and lace in (0, 1)
                    and bits
                    in {
                        0: (1, 2, 4, 8, 16),
                        2: (8, 16),
                        3: (1, 2, 4, 8),
                        4: (8, 16),
                        6: (8, 16),
                    }.get(color, ())
                )
                self.offset = self.end = end
            elif tag == b"IDAT":
                _check((tag not in seen or previous == tag) and (color != 3 or b"PLTE" in seen))
                total += length
            elif tag == b"PLTE":
                _check(
                    tag not in seen
                    and b"IDAT" not in seen
                    and 0 < length <= 768
                    and length % 3 == 0
                )
            elif tag == b"IEND":
                _check(length == 0 and total and end == len(self.data), "PNG 结尾或图像数据异常")
                return
            elif tag in (b"caBX", b"c2pa", b"dSIG", b"acTL", b"fcTL", b"fdAT"):
                self.lock("含内容凭证、签名或动画数据")
            elif tag in (b"tEXt", b"iTXt", b"zTXt", b"eXIf"):
                _check(length <= _LIMIT, "元数据块超出安全读取上限")
                payload = self.data[pos + 8 : end - 4]
                if tag == b"eXIf":
                    if tag in seen:
                        self.lock("多个 EXIF 块")
                    self.exif(payload.removeprefix(b"Exif\0\0"))
                else:
                    self.png_text(tag, payload, pos, end)
            elif tag[:1].isupper():
                raise ValueError("PNG 关键块异常")
            elif tag.lower() == b"aigc":
                self.lock("存在自定义 AIGC 块")
            pos, previous = end, tag
            seen.add(tag)
        raise ValueError("缺少 PNG 结束块")

    def old_xmp(self, payload):
        # 早期相册使用 XMP + NUL 前缀。只解析，不改包头、XML、填充或末尾 NUL。
        self.legacy += 1
        if self.legacy > 1:
            self.lock("多个旧式 XMP 包，保留原件")
        packet = _Reader(b"")
        packet.kind = "legacy"
        try:
            packet.xml(payload.rstrip(b"\0"), 0, len(payload))
        except (ValueError, expat.ExpatError, LookupError, OverflowError):
            self.lock("旧式 XMP 不能完整读取")
        for warning in packet.alert:
            self.lock(warning)
        for record, origin in zip(packet.records, packet.sources):
            _check(len(self.records) < 32, "标识字段过多")
            self.records.append(record)
            self.sources.append(origin)

    def readonly(self):
        info, blocks = formats.probe(self.data)
        self.width, self.height = info["width"], info["height"]
        self.orientation = info.get("orientation", 1)
        self.lock(self.kind.upper() + " 仅支持静态主图检查，其他标识未全面覆盖")
        if info.get("limited"):
            self.lock("部分元数据超过读取上限")
        for tag, payload in blocks:
            try:
                if tag == b"XMP ":
                    self.xml(payload.rstrip(b"\0"), 0, len(payload))
                elif tag == b"EXIF":
                    self.exif(payload.removeprefix(b"Exif\0\0"))
                elif tag == b"TEXT":
                    self.text("", payload, self.kind.upper() + " · EXIF UserComment")
                elif tag == b"C2PA":
                    self.lock("存在内容凭证线索，未在此格式验签")
            except (ValueError, expat.ExpatError, LookupError, OverflowError, struct.error):
                self.lock("部分 XMP 或 EXIF 无法完整解读")
        if self.records:
            self.lock("已读取 AIGC 相关记录")
        elif b"aigc" in self.data.lower():
            self.lock("发现 AIGC 线索但未能完整解析")
        else:
            self.lock("无法排除其他声明")

    def jpeg(self):
        pos, frames, scans, exifs = 2, 0, 0, 0
        self.offset = self.end = pos
        buf = self.data
        while pos < len(buf):
            _check(buf[pos] == 255, "JPEG 段边界异常")
            while pos < len(buf) and buf[pos] == 255:
                pos += 1
            _check(pos < len(buf))
            marker, start = buf[pos], pos - 1
            pos += 1
            if marker == 0xD9:
                _check(pos == len(buf) and scans and frames == 1, "JPEG 图像或结束段异常")
                return
            _check(marker not in (0, 1) and not 0xD0 <= marker <= 0xD8)
            _check(pos + 2 <= len(buf))
            length = int.from_bytes(buf[pos : pos + 2], "big")
            end = pos + length
            _check(length >= 2 and end <= len(buf), "JPEG 段长度异常")
            item = buf[pos + 2 : end]
            pos = end
            if marker in (0xC0, 0xC1, 0xC2):
                frames += 1
                _check(len(item) >= 9 and len(item) == 6 + 3 * item[5])
                self.height, self.width = struct.unpack_from(">HH", item, 1)
                _check(self.height and self.width)
            elif marker == 0xDA:
                _check(frames == 1 and len(item) >= 6 and len(item) == 4 + 2 * item[0])
                scans += 1
                # 搜索下一段时跳过熵编码转义和 restart 标志，兼容渐进式 JPEG。
                nxt = re.compile(rb"\xff[^\x00\xff\xd0-\xd7]").search(buf, pos)
                _check(nxt and nxt.start() > pos, "JPEG 扫描数据不完整")
                pos = nxt.start()
            elif 0xE0 <= marker <= 0xEF or marker == 0xFE:
                self.meta_size += len(item)
                _check(self.meta_size <= 8 * _LIMIT, "元数据过大")
                if formats.PREVIEW_TAG in item:
                    self.lock("仅供检查的屏幕预览，禁止作为原件写入")
                if marker == 0xE1 and item.startswith(_LEGACY):
                    self.old_xmp(item[len(_LEGACY):])
                elif marker == 0xE1 and item.startswith(_JX):
                    self.xml(item[len(_JX) :], start, end)
                elif marker == 0xE1 and item.startswith(b"Exif\0\0"):
                    exifs += 1
                    if exifs > 1:
                        self.lock("多个 EXIF 段")
                    self.exif(item[6:])
                elif (
                    marker == 0xEB
                    or item.startswith(b"MPF\0")
                    or b"c2pa" in item.lower()
                    or b"xmp/extension/" in item.lower()
                ):
                    self.lock("检测到内容凭证线索、扩展 XMP 或多图结构")
                elif marker == 0xFE:
                    self.text("", _clean_text(item), "JPEG COM")
                elif marker == 0xE1 or b"aigc" in item.lower():
                    self.lock("含未知 APP1 或其他标识线索")
                if not self.packets and marker in (0xE0, 0xE1) and not frames:
                    self.offset = self.end = end
        raise ValueError("缺少 JPEG 结束段")

    def result(self):
        try:
            _check(self.kind, formats.unsupported(self.data))
            if self.kind == "png":
                self.png()
            elif self.kind == "jpeg":
                self.jpeg()
                if self.packets and self.legacy and not self.records:
                    self.lock("旧式和标准 XMP 同时存在，禁止重复新增")
            else:
                self.readonly()
            if len(self.records) > 1:
                self.lock("发现多个标识，请核实原件")
            if self.alert:
                state = "protected"
                message = "，".join(self.alert) + "。仅供查看"
            elif self.records:
                state, message = "present", "已读到 AIGC 标识，保留原值，禁止重复写入"
            else:
                state, message = "none", "在支持的元数据位置未检出 AIGC 标识"
        except (
            ValueError,
            zlib.error,
            expat.ExpatError,
            struct.error,
            LookupError,
            OverflowError,
        ) as err:
            state = "invalid"
            message = (
                str(err)
                if type(err) is ValueError and re.search("[一-龥]", str(err))
                else "图片或元数据解析失败，禁止写入"
            )
        return dict(
            format=self.kind,
            width=self.width,
            height=self.height,
            state=state,
            writable=state == "none",
            message=message,
            records=self.records,
            sources=self.sources,
            **({"orientation": self.orientation} if self.kind in formats.READ_ONLY else {}),
            **({"legacy_xmp": True} if self.legacy else {}),
        )


def inspect_image(data: bytes) -> dict:
    """读取受支持的位置。none 不证明图像由谁制作，也不排除其他水印。"""
    return _Reader(data).result()


def embed(data: bytes, producer: str, content_id: str, label: str = "1") -> bytes:
    """只在首次声明时生成新副本，任何非预期结果均拒绝交付。"""
    source = _Reader(data)
    info = source.result()
    _check(info["writable"], info["message"])
    _check(label in ("1", "2", "3"), "请选择有效的生成合成标签")
    for value in (producer, content_id):
        _check(
            isinstance(value, str)
            and 1 <= len(value) <= 128
            and value.isprintable()
            and value == value.strip()
            and "\\" not in value,
            "生成服务方和制作编号各需 1–128 个可显示字符，请去除首尾空格与反斜线",
        )
    entry = dict(zip(_FIELDS, (label, producer, content_id, "", producer, content_id, "")))
    value = escape(json.dumps(entry, ensure_ascii=False, separators=(",", ":")))
    insert = (
        f'<rdf:Description xmlns:rdf="{_RDF}" rdf:about="" xmlns:TC260="{_TC}">'
        f"<TC260:AIGC>{value}</TC260:AIGC></rdf:Description>"
    ).encode("utf-8")
    if source.xmp:
        pos = source.rdf_end
        xml = source.xmp[:pos] + insert + source.xmp[pos:]
    else:
        xml = (
            b'<x:xmpmeta xmlns:x="adobe:ns:meta/">'
            + f'<rdf:RDF xmlns:rdf="{_RDF}">'.encode("ascii")
            + insert
            + b"</rdf:RDF></x:xmpmeta>"
        )
    if source.kind == "png":
        addition = _chunk(b"iTXt", _PX + xml)
    else:
        size = 2 + len(_JX) + len(xml)
        _check(size <= 65535, "写入后将超过 JPEG APP1 大小上限")
        addition = b"\xff\xe1" + struct.pack(">H", size) + _JX + xml
    out = data[: source.offset] + addition + data[source.end :]
    check = inspect_image(out)
    _check(
        check["state"] == "present" and check["records"] == [entry],
        "写后读回与声明不符，已停止导出",
    )
    return out
