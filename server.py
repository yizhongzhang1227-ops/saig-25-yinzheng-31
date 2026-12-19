"""印证 3.1 | local checks by default. Remote verification only with explicit per-image consent."""

import argparse
import csv
import hashlib
import io
import json
import math
import os
import platform
import re
import secrets
import sqlite3
import sys
import tempfile
import threading
import time
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, quote, unquote, parse_qs

import metadata
import ocr
import rules
import folio
import layers
import guide_next
import gate, bench, queue31, formats

ROOT = Path(__file__).resolve().parent
LEGACY = Path.home() / "Library/Application Support/SAIG-Yinzheng"
DEFAULT=Path.home()/"Library/Application Support/SAIG-Yinzheng-3.1"
DATA=DEFAULT
POOL = ThreadPoolExecutor(max_workers=2)
TOKEN = secrets.token_urlsafe(24)
LIMIT = 20 * 1024 * 1024
FIELDS = ["material", "kind", "owner", "source", "license", "proof", "scope", "model", "note"]
VERDICTS = {
    "yes": "有标识",
    "no": "未检出",
    "error": "失败",
    "review": "待复核",
    "working": "识别中",
}
META = {"present": "有标识", "none": "未检出", "protected": "受保护", "invalid": "异常"}
dump = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":"))


def now():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def valid(ok, why):
    if not ok:
        raise ValueError(why)


@contextmanager
def db():
    con = sqlite3.connect(DATA / "works.sqlite3", timeout=15)
    con.row_factory = sqlite3.Row
    try:
        with con:
            yield con
    finally:
        con.close()


def init():
    DATA.mkdir(parents=True, exist_ok=True, mode=0o700)
    if DATA==DEFAULT and not (DATA/'works.sqlite3').exists() and (LEGACY/'works.sqlite3').is_file():
        # Snapshot once. Keep 3.0 and its machine results intact for comparison.
        with tempfile.TemporaryDirectory(dir=DATA) as temp:
            stage=Path(temp)/"migration.db"
            source=sqlite3.connect((LEGACY/"works.sqlite3").as_uri()+"?mode=ro",uri=True,timeout=20)
            target=sqlite3.connect(stage)
            try:
                source.backup(target)
                target.execute("PRAGMA journal_mode=DELETE")
                target.execute("CREATE TABLE IF NOT EXISTS pre31 AS SELECT id,ocr,meta,elapsed FROM works")
                target.execute("UPDATE works SET ocr=NULL,elapsed=NULL")
                target.execute("DELETE FROM evidence_v3")
                target.commit()
                valid(target.execute("PRAGMA quick_check").fetchone()[0]=="ok","旧数据库副本检查失败")
            finally:
                target.close();source.close()
            try:os.link(stage,DATA/"works.sqlite3")
            except FileExistsError:pass
    with db() as c:
        c.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS batches(id INTEGER PRIMARY KEY, name TEXT, created TEXT);
        CREATE TABLE IF NOT EXISTS works(id INTEGER PRIMARY KEY, batch INTEGER, name TEXT, ts TEXT,
           digest TEXT, size INTEGER, meta TEXT, ocr TEXT, review TEXT DEFAULT '', materials TEXT DEFAULT '[]',
           output TEXT, elapsed REAL, original BLOB, copy BLOB);
        CREATE INDEX IF NOT EXISTS grouped ON works(batch);
        CREATE TABLE IF NOT EXISTS measurements(
           work_id INTEGER PRIMARY KEY REFERENCES works(id), record TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS evidence_v3(work_id INTEGER PRIMARY KEY, digest TEXT NOT NULL, analysis TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS provider_v3(id INTEGER PRIMARY KEY, digest TEXT NOT NULL, result TEXT NOT NULL, proof BLOB);
        CREATE INDEX IF NOT EXISTS by_digest_v3 ON provider_v3(digest,id DESC);
        CREATE TABLE IF NOT EXISTS log(id INTEGER PRIMARY KEY, batch INTEGER, ts TEXT, event TEXT, detail TEXT);
        """)
        bench.init(c)
        first = not c.execute("SELECT 1 FROM batches LIMIT 1").fetchone()
        if first:
            c.execute("INSERT INTO batches VALUES (1,?,?)", ("江岸图集 · 20 张样图", now()))
            for i, p in enumerate(
                sorted(f for f in (ROOT / "samples").iterdir() if f.suffix in (".jpg", ".png")), 1
            ):
                b = p.read_bytes()
                add(c, 1, p.name, b)
            audit(c, 1, "样图入库", "演示声明和登记均为模拟。像素识别与元数据检查分别执行。")
        ids = list(
            c.execute("""SELECT w.id,w.ocr IS NULL FROM works w
          LEFT JOIN evidence_v3 AS v ON w.id=v.work_id AND v.digest=w.digest
          WHERE w.ocr IS NULL OR v.analysis IS NULL ORDER BY w.id DESC""")
        )
    for i, need_ocr in ids:
        POOL.submit(scan, i, bool(need_ocr))


def audit(c, batch, event, detail):
    c.execute(
        "INSERT INTO log(batch,ts,event,detail) VALUES(?,?,?,?)", (batch, now(), event, detail)
    )


def add(c, batch, name, b):
    valid(formats.PREVIEW_TAG not in b[:65536],"这是印证内部预览图，请选择原始文件。")
    info = metadata.inspect_image(b)
    valid(info["state"] != "invalid", info["message"])
    valid(
        0 < info["width"] * info["height"] <= 42000000
        and max(info["width"], info["height"]) <= 16000,
        "尺寸超出限制，请选单边 ≤16000 像素且总像素 ≤4200 万的图片",
    )
    valid(len(dump(info)) <= 180000, "文件标识过大，请人工核对")
    valid(c.execute("SELECT 1 FROM batches WHERE id=?", (batch,)).fetchone(), "未找到批次")
    cur = c.execute(
        "INSERT INTO works(batch,name,ts,digest,size,meta,original) VALUES (?,?,?,?,?,?,?)",
        (batch, name, now(), sha(b), len(b), dump(info), b),
    )
    return cur.lastrowid


def scan(i, need_ocr=True):
    t = time.monotonic()
    with db() as c:
        r = c.execute(
            "SELECT batch,name,original,meta,digest,ocr FROM works WHERE id=?", (i,)
        ).fetchone()
    if not r:
        return
    duration = 0
    analysis = {"state": "error", "ts": now()}
    try:
        with tempfile.NamedTemporaryFile(
            dir=DATA, suffix="." + json.loads(r["meta"])["format"]
        ) as tmp:
            tmp.write(r["original"])
            tmp.flush()
            started=time.monotonic()
            result = ocr.detect(tmp.name) if need_ocr else json.loads(r["ocr"])
            duration=time.monotonic()-started
            try:
                analysis = layers.check(tmp.name)
            except Exception:
                analysis = {"state":"error","ts":now()}
        result["lines"] = result.get("lines", [])[:100]
        result["matches"] = result.get("matches", [])[:15]
    except Exception:
        result = {
            "status": "error",
            "matches": [],
            "lines": [],
            "reason": "本机识别失败，请检查图片和系统环境后重试。",
        }
    elapsed = round(time.monotonic() - t, 2)
    with db() as c:
        c.execute(
            "INSERT OR REPLACE INTO evidence_v3 VALUES(?,?,?)", (i, r["digest"], dump(analysis))
        )
        if need_ocr:
            clean_meta=metadata.inspect_image(r["original"])
            if clean_meta["state"]!="invalid":c.execute("UPDATE works SET meta=? WHERE id=?",(dump(clean_meta),i))
            bench.capture(c,i,result,duration)
            c.execute("UPDATE works SET ocr=?,elapsed=? WHERE id=?", (dump(result), elapsed, i))
        audit(
            c, r["batch"], "本机溯源", r["name"] + " · C2PA / SD / 鉴别模型 · " + analysis["state"]
        )
        if not need_ocr:
            return
        audit(
            c,
            r["batch"],
            "显式检测",
            r["name"] + " · " + VERDICTS[result["status"]] + " · " + str(elapsed) + " s",
        )


def summary(c, batch):
    rows = c.execute(
        """SELECT id,batch,name,ts,works.digest AS digest,size,meta,ocr,review,materials,output,elapsed,
                  m.record AS measure, v.analysis AS local_result,
              (SELECT p.result FROM provider_v3 p WHERE p.digest=works.digest ORDER BY p.id DESC LIMIT 1) AS online
           FROM works LEFT JOIN measurements AS m ON m.work_id=works.id
           LEFT JOIN evidence_v3 AS v ON v.work_id=works.id AND v.digest=works.digest
           WHERE batch=? ORDER BY id""",
        (batch,),
    )
    items = []
    for r in rows:
        d = dict(r)
        for k in ["meta", "ocr", "materials", "output", "measure"]:
            d[k] = json.loads(d[k]) if d[k] else None
        d["ocr"] = d["ocr"] or {
            "status": "working",
            "matches": [],
            "lines": [],
            "reason": "正在本机识别文字…",
        }
        local, provider = d.pop("local_result"), d.pop("online")
        d["layers"] = layers.combine(
            d, json.loads(local) if local else None, json.loads(provider) if provider else None
        )
        d["advice"] = rules.assess(d)
        d['gate']=gate.evaluate(d)
        if d['gate']['state']!='wait':
            d['advice'].update(title=d['gate']['title'],summary=d['gate']['summary'],tasks=d['gate']['tasks'])
        items.append(d)
    return items


def snapshot(batch):
    with db() as c:
        groups = [
            dict(r) for r in c.execute("SELECT id,name,created FROM batches ORDER BY id DESC")
        ]
        batch = batch or groups[0]["id"]
        rows = summary(c, batch)
        panel=bench.get(c,batch)
        logs = [
            dict(r)
            for r in c.execute(
                "SELECT * FROM log WHERE batch=? ORDER BY id DESC LIMIT 100", (batch,)
            )
        ]
    return dict(
        batch=batch,
        groups=groups,
        build="3.1",
        exam=panel,
        job=queue31.status(batch),
        api_available=bool(os.environ.get("OPENAI_API_KEY", "").strip()),
        items=rows,
        logs=logs,
        os=platform.mac_ver()[0],
        python=platform.python_version(),
        sqlite=sqlite3.sqlite_version,
    )


def write_copy(c, r, data):
    valid(r["batch"] != -25, "武汉作品为本机对照稿，不可写入。")
    valid(data.get("authorized") is True, "需确认已获授权并核对声明")
    valid(not r["output"], "已有已验证副本，请直接下载")
    valid(r["ocr"] and json.loads(r["ocr"])["status"] != "error", "请先完成图片识别，确认文件可读")
    b = metadata.embed(r["original"], data["producer"], data["content_id"], data["label"])
    c.execute("UPDATE works SET copy=? WHERE id=? AND copy IS NULL", (b, r["id"]))
    saved = c.execute("SELECT copy FROM works WHERE id=?", (r["id"],)).fetchone()[0]
    checked = metadata.inspect_image(saved)
    valid(checked["state"] == "present" and saved == b, "副本持久化校验失败")
    out = {"digest": sha(saved), "size": len(saved), "ts": now(), "meta": checked}
    c.execute("UPDATE works SET output=? WHERE id=?", (dump(out), r["id"]))
    return out


def save_measure(c, row, data):
    """按所选显示方向换算整图行距，人工估测不改变识别或复核结论。"""
    meta = json.loads(row["meta"])
    dimensions = (meta["width"], meta["height"])
    height, top, bottom = data.get("height"), data.get("top"), data.get("bottom")
    valid(type(height) is int and height in dimensions, "整图像素高度与原件尺寸不符")
    valid(
        all(type(v) in (int, float) and 0 <= v <= 1 and math.isfinite(v) for v in (top, bottom))
        and top < bottom,
        "请按从上到下的顺序标出字形边界",
    )
    distance = (bottom - top) * height
    # 正值遵循 JavaScript Math.round，避免 Python round 的偶数舍入。
    integral = math.floor(distance)
    px = integral + int(distance - integral >= 0.5)
    valid(1 <= px <= height, "两条测量线相距不足 1 像素，请重新标记")
    threshold = (min(dimensions) + 19) // 20
    record = dict(height=height, top=top, bottom=bottom, px=px, threshold=threshold, ts=now())
    c.execute(
        """INSERT INTO measurements(work_id,record) VALUES(?,?)
                 ON CONFLICT(work_id) DO UPDATE SET record=excluded.record""",
        (row["id"], dump(record)),
    )
    audit(
        c,
        row["batch"],
        "人工估测字高",
        f"{row['name']} · {px} px · 短边 5% 参考阈值 {threshold} px",
    )
    return record


def act(mode, d):
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        if mode == "batch":
            n = str(d.get("name", "")).strip()
            valid(0 < len(n) <= 70, "请输入批次名称")
            bid = c.execute("INSERT INTO batches(name,created) VALUES (?,?)", (n, now())).lastrowid
            audit(c, bid, "新批次", n)
            return dict(batch=bid)
        if mode == "measure":
            valid(
                isinstance(d, dict) and type(d.get("id")) is int and 0 < d["id"] < 2**63,
                "作品编号无效",
            )
        r = c.execute("SELECT * FROM works WHERE id=?", (int(d["id"]),)).fetchone()
        valid(r is not None, "找不到这张图片")
        name = r["name"]
        bid = r["batch"]
        if mode == "measure":
            return {"ok": True, "measure": save_measure(c, r, d)}
        if mode == "embed":
            out = write_copy(c, r, d)
            audit(c, bid, "写入并读回", name + " · TC260:AIGC · " + out["digest"][:16])
        elif mode == "read":
            valid(r["copy"], "尚未生成副本")
            info = metadata.inspect_image(r["copy"])
            valid(
                info == json.loads(r["output"])["meta"]
                and sha(r["copy"]) == json.loads(r["output"])["digest"],
                "副本与记录不符",
            )
            audit(c, bid, "复验一致", name + " · 从存储的副本重新解析标识及 SHA-256")
        elif mode == "review":
            valid(d["value"] in ["", "yes", "no"], "无效复核值")
            c.execute("UPDATE works SET review=? WHERE id=?", (d["value"], r["id"]))
            audit(c, bid, "人工复核", name + " · " + VERDICTS.get(d["value"], "恢复自动判读"))
        elif mode == "rescan":
            valid(r["ocr"], "正在检查")
            c.execute("UPDATE works SET ocr=NULL,elapsed=NULL WHERE id=?", (r["id"],))
            c.execute("DELETE FROM evidence_v3 WHERE work_id=?", (r["id"],))
            audit(c, bid, "重新检测", name + " · 保留已有人工复核")
        elif mode == "save":
            materials = d["materials"]
            valid(
                isinstance(materials, list) and 1 <= len(materials) <= 30,
                "每张作品请登记 1 至 30 项素材",
            )
            cleaned = []
            for m in materials:
                valid(
                    isinstance(m, dict) and all(isinstance(m.get(k, ""), str) for k in FIELDS),
                    "素材字段应为文字",
                )
                a = {k: m.get(k, "").strip() for k in FIELDS}
                valid(all(len(s) <= 500 for s in a.values()), "单项限 500 字")
                valid(
                    all(a[k] for k in ("material", "kind", "source", "license")),
                    "请补全素材名称、类型、来源和授权状态",
                )
                cleaned.append(a)
            c.execute("UPDATE works SET materials=? WHERE id=?", (dump(cleaned), r["id"]))
            audit(c, bid, "登记来源", name + " · " + str(len(cleaned)) + " 项")
        else:
            raise ValueError("未知请求")
    if mode == "rescan":
        POOL.submit(scan, int(d["id"]))
    return {"ok": True}


def sheet(batch, kind):
    with db() as c:
        rows = summary(c, batch)
        audit(c, batch, "导出登记表", str(len(rows)) + " 件作品 · " + kind.upper())
    if kind == "json":
        return dump(
            {
                "exported": now(),
                "batch": batch,
                "sample": batch in (1, -25),
                "works": rows,
                "measure_note": "measure.px 为人工估测字高，threshold 为短边 5% 向上取整的像素参考值，不作合规判定。",
            }
        ).encode()
    out = io.StringIO()
    writer = csv.writer(out, quoting=csv.QUOTE_ALL)
    writer.writerow(
        "批次编号 样图 作品序号 文件名 作品SHA256 导入时间 自动判读 人工复核 显式结论 文字证据 原件隐式状态 原件标识JSON 副本SHA256 副本读回JSON 素材名称 类型 权利人 来源 授权状态 凭证位置 用途范围 模型与版本 备注 字高人工估测px 短边5%参考阈值px 测量整图高px 上边界比例 下边界比例 测量时间 本地检查状态 来源提示 复核意见 C2PA状态 C2PA签名主体 C2PA创建类型 工具 时间戳可信 SD像素水印 SD标记 SynthID结果 SynthID渠道 SynthID登记时间 模型状态 生成倾向分非概率 鉴别器 权重修订 第二模型 第二模型修订 第二模型分数 双模型比对 发布前结论 优先事项 整改建议".split()
    )

    def safe(v):
        x = str(v)
        return (
            "'" + x
            if x.lstrip().startswith(("=", "+", "-", "@", "＝", "＋", "－", "＠"))
            or x.startswith(("\r", "\n", "\t"))
            else x
        )

    for r in rows:
        label = r["ocr"]["status"]
        copy = r["output"] or {}
        vals = [
            batch,
            "是" if batch in (1, -25) else "否",
            r["id"],
            r["name"],
            r["digest"],
            r["ts"],
            VERDICTS[label],
            VERDICTS.get(r["review"], ""),
            VERDICTS[r["review"] or label],
            " / ".join(m["text"] for m in r["ocr"]["matches"]),
            META[r["meta"]["state"]],
            dump(r["meta"]["records"]),
            copy.get("digest", ""),
            dump(copy.get("meta", {}).get("records", [])),
        ]
        measure = r["measure"] or {}
        g=r["gate"]
        other=r["layers"]["model"].get("second") or {}
        final=[other.get("model",""),other.get("revision",""),round(100*other["score"],2) if other.get("score") is not None else "",g["comparison"],g["label"],g["title"],g["summary"]]
        dimensions = [
            measure.get(k, "") for k in ("px", "threshold", "height", "top", "bottom", "ts")
        ]
        for m in r["materials"] or [{"license": "未登记"}]:
            writer.writerow(
                map(safe, vals + [m.get(k, "") for k in FIELDS] + dimensions + layers.as_csv(r) + final)
            )
    return out.getvalue().encode("utf-8-sig")


SAMPLES = [('江上落日', '江上落日', '印证', '模拟图形'), ('轮渡慢行', '轮渡慢行', '印证', '模拟图形'), ('江城夜场', '江城夜场', '印证', '模拟图形'), ('沿江骑行', '沿江骑行', '印证', '模拟图形'), ('窗边的猫', '窗边的猫', '印证', '模拟图形'), ('东湖菱角', '东湖菱角', '印证', '模拟图形')]

def portfolio():
    return sorted(x for x in (ROOT / "portfolio").iterdir() if x.suffix in (".png", ".jpg"))


def gallery():
    # Added on request only. Never replace pre-existing batches, reviews or source notes.
    ids = []
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        if not c.execute("SELECT id FROM batches WHERE id=-25").fetchone():
            files = portfolio()
            valid(len(files) == len(SAMPLES), "武汉样稿文件不齐，请完整解压。")
            c.execute("INSERT INTO batches VALUES(-25,?,?)", ("武汉文创 · 六件样稿", now()))
            for n, (f, (name, place, project, kind)) in enumerate(zip(files, SAMPLES)):
                source="印证 · tests/prints.cjs 自制模拟图集"
                i = add(c, -25, f.name, f.read_bytes())
                row = dict(
                    material=place + " · " + kind,
                    kind="自制图形",
                    owner=project + "项目 · 演示资料",
                    source=source,
                    license="待核实",
                    proof="portfolio/" + f.name,
                    scope="本机自查演示，其他用途需单独核实",
                    model="AI 辅助编程，几何图形由绘制脚本生成",
                    note="模拟登记。画面含 AI 辅助生成内容，具体授权与制作过程请向提供方复核。",
                )
                c.execute("UPDATE works SET materials=? WHERE id=?", (dump([row]), i))
                ids.append(i)
            audit(c, -25, "样稿入库", "印证演示图集 · 六件完整样稿，来源登记供本机演示。")
    for i in ids:
        POOL.submit(scan, i)
    return {"batch": -25}


def book(batch, photos):
    with db() as c:
        c.execute("BEGIN")
        name = c.execute("SELECT name FROM batches WHERE id=?", (batch,)).fetchone()
        valid(name, "找不到这个批次")
        items = summary(c, batch)
        valid(items, "请先导入图片。")
        valid(all(r["ocr"]["status"] != "working" for r in items), "请等本批识别完成再导出。")
        files = {}
        if photos:
            valid(
                sum(r["size"] for r in items) <= 64 * 1024 * 1024,
                "原件合计超出 64 MiB，请选择无图版或分小批次。",
            )
            files = dict(c.execute("SELECT id,original FROM works WHERE batch=?", (batch,)))
    html = folio.build(name[0], items, files, batch in (1, -25))
    with db() as c:
        audit(c, batch, "生成审稿册", ("含原图" if photos else "无图版") + f" · {len(items)} 件")
    return html


class LocalServer(ThreadingHTTPServer):
    request_queue_size=128
    daemon_threads=True

def screen(data,nonce):
    # Serve the small first-party assets with the shell to avoid dead UI on a dropped script.
    def asset(n):return (ROOT/"static"/n).read_bytes()
    css=b"\n".join(asset(k+".css") for k in ("style","studio","trace","release"))
    js=b";\n".join(asset(k+".js") for k in ("trace","release","studio","app"))
    data=re.sub(rb'<link rel="stylesheet"[^>]*>|<script defer src="[^"]+"></script>',b'',data)
    data=data.replace(b'</head>',b'<style>'+css+b'</style></head>')
    data=data.replace(b'</body>',b'<script nonce="'+nonce.encode('ascii')+b'">'+js+b'</script></body>')
    return data

class Handler(BaseHTTPRequestHandler):
    protocol_version="HTTP/1.1"
    timeout=14

    def log_message(self, *args):
        pass

    def reply(self, body, mime="application/json; charset=utf-8", code=200, filename=None):
        if not isinstance(body, bytes):
            body = dump(body).encode()
        if code>=400:self.close_connection=True
        self.send_response(code)
        if self.close_connection:self.send_header("Connection","close")
        self.send_header("Content-Type", mime)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self' " + ("'nonce-"+self.page_nonce+"'; " if getattr(self,"page_nonce","") else "; ") + "img-src 'self' blob: data:; style-src 'self' 'unsafe-inline'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
        )
        self.send_header(
            "Cache-Control",
            "private, max-age=1800" if mime.startswith("image/") and not filename else "no-store",
        )
        if filename:
            self.send_header(
                "Content-Disposition", "attachment; filename*=UTF-8''" + quote(filename, safe="")
            )
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def dispatch(self):
        self.page_nonce=None
        host = "127.0.0.1:" + str(self.server.server_port)
        valid(self.headers.get("Host") == host, "请使用本机启动链接")
        valid(self.headers.get("Sec-Fetch-Site", "none") in ("same-origin", "none"), "拒绝外部请求")
        u = urlsplit(self.path)
        path = u.path
        q = parse_qs(u.query)
        if self.command == "POST":
            valid(
                self.headers.get("X-Desk") == TOKEN
                and self.headers.get("Origin", "http://" + host) == "http://" + host,
                "页面已过期，请刷新",
            )
            n = int(self.headers.get("Content-Length", "0"))
            valid(
                0
                < n
                <= (
                    LIMIT
                    if path == "/api/import"
                    else (4500000 if path == "/api/provider" else 300000)
                ),
                "空文件或内容超限",
            )
            if path == "/api/guide-next":
                valid(n <= 120, "仅支持预设问题类别和检查进度")
                return self.reply(guide_next.recommend(json.loads(self.rfile.read(n))))
            b = self.rfile.read(n)
            if path=="/api/bench":
                data=json.loads(b)
                with db() as c:
                    result=bench.action(c,data)
                    op=data.get("op")
                    audit(c,int(data["batch"]),"导师验收",dict(create="建立验收清单",seal="封存初判",mark="逐张核对",key="比对参考答案")[op])
                return self.reply(result)
            if path=="/api/bulk":
                payload=json.loads(b)
                if payload.get("stop") is True:return self.reply(queue31.stop(int(payload["batch"])))
                return self.reply(queue31.start(db,audit,payload))
            if path == "/api/provider":
                return self.reply(layers.provider(db, audit, json.loads(b)))
            if path == "/api/folio":
                args = json.loads(b)
                batch = int(args["batch"])
                photos = args.get("photos") is True
                kind = "图文" if photos else "无图"
                return self.reply(
                    book(batch, photos),
                    "text/html; charset=utf-8",
                    filename=f"印证-{kind}审稿册-{batch}.html",
                )
            if path == "/api/gallery":
                return self.reply(gallery())
            if path == "/api/import":
                bid = int(q["batch"][0])
                valid(bid > 1, "请新建批次，保留样图集")
                name = re.sub(r"[\x00-\x1f/\\]", "_", q["name"][0])[:180]
                with db() as c:
                    c.execute("BEGIN IMMEDIATE")
                    valid(
                        c.execute("SELECT COUNT(*) FROM works WHERE batch=?", (bid,)).fetchone()[0]
                        < 100,
                        "每批限 100 张，请新建批次",
                    )
                    valid(not c.execute("SELECT 1 FROM panel31 WHERE batch=?",(bid,)).fetchone(),"验收清单已固定，请新建批次。")
                    i = add(c, bid, name, b)
                    audit(c, bid, "读取原件", name + " · " + sha(b)[:16])
                POOL.submit(scan, i)
                return self.reply(dict(id=i))
            return self.reply(act(path.split("/")[-1], json.loads(b)))
        if path in ("/release.js","/release.css"):
            file=ROOT/"static"/path[1:]
            return self.reply(file.read_bytes(),("text/css" if path.endswith(".css") else "text/javascript")+"; charset=utf-8")
        if path == "/river.png":
            return self.reply((ROOT / "static/river.png").read_bytes(), "image/png")
        if path == "/art":
            n = int(q["n"][0])
            valid(0 <= n < len(SAMPLES), "无此样稿")
            f = portfolio()[n]
            return self.reply(f.read_bytes(), "image/png" if f.suffix == ".png" else "image/jpeg")
        if path in [
            "/",
            "/app.js",
            "/style.css",
            "/studio.css",
            "/studio.js",
            "/trace.css",
            "/trace.js",
        ]:
            f = ROOT / "static" / (path[1:] or "index.html")
            mime = {".html": "text/html", ".js": "text/javascript", ".css": "text/css"}[f.suffix]
            data = f.read_bytes().replace(b"__TOKEN__", TOKEN.encode())
            if path == "/":
                mode = b"local" if guide_next.route() == "local" else b"saig"
                data = data.replace(b"__GUIDE_MODE__", mode)
                self.page_nonce=secrets.token_urlsafe(24)
                data=screen(data,self.page_nonce)
            return self.reply(data, mime + "; charset=utf-8")
        batch = int(q.get("batch", [0])[0])
        if path == "/proof":
            with db() as c:
                proof = c.execute(
                    """SELECT p.proof,p.result FROM works w JOIN provider_v3 p ON w.digest=p.digest
                                   WHERE w.id=? ORDER BY p.id DESC LIMIT 1""",
                    (int(q["id"][0]),),
                ).fetchone()
            valid(
                proof and proof[0] and sha(proof[0]) == json.loads(proof[1]).get("proof"),
                "未保存可用的官网截图",
            )
            return self.reply(proof[0], "image/png")
        if path=="/exam.csv":
            with db() as c:raw=bench.sheet(bench.get(c,batch))
            return self.reply(raw,"text/csv; charset=utf-8",filename=f"印证-验收成绩-{batch}.csv")
        if path=="/fixes.html":
            with db() as c:
                n=c.execute("SELECT name FROM batches WHERE id=?",(batch,)).fetchone()
                valid(n,"无此批次")
                raw=gate.report(summary(c,batch),n[0])
            return self.reply(raw,"text/html; charset=utf-8",filename=f"印证-整改清单-{batch}.html")
        if path == "/api/state":
            return self.reply(snapshot(batch))
        if path == "/api/truth" and batch == 1:
            return self.reply((ROOT / "samples/truth.json").read_bytes())
        if path in ("/image", "/download"):
            with db() as c:
                r = c.execute(
                    "SELECT name,original,copy,meta,output FROM works WHERE id=?",
                    (int(q["id"][0]),),
                ).fetchone()
            valid(r is not None, "无此记录")
            fmt = json.loads(r["meta"])["format"]
            copy = path == "/download"
            if copy:
                valid(
                    r["copy"] and sha(r["copy"]) == json.loads(r["output"])["digest"],
                    "无可验证的副本",
                )
            fn = Path(r["name"]).stem + "-已标识." + fmt if copy else None
            if not copy and fmt in ("heic","heif","webp"):
                return self.reply(formats.preview(r["original"]),"image/jpeg")
            return self.reply(r["copy"] if copy else r["original"], "image/" + fmt, filename=fn)
        if path in ("/export.csv", "/export.json"):
            kind = path.split(".")[-1]
            return self.reply(
                sheet(batch, kind),
                "text/csv; charset=utf-8" if kind == "csv" else "application/json",
                filename="印证-来源登记-" + str(batch) + "." + kind,
            )
        self.reply({}, code=404)

    def do_GET(self):
        try:
            self.dispatch()
        except (BrokenPipeError, ConnectionResetError):
            pass
        except (KeyError, IndexError, TypeError, AttributeError, ValueError, OverflowError) as exc:
            self.reply(
                {"error": str(exc) if isinstance(exc, ValueError) else "请求参数有误"}, code=400
            )
        except Exception:
            self.reply({"error": "本机处理失败，请检查磁盘空间与文件权限。"}, code=500)

    do_POST = do_GET


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=18231)
    parser.add_argument("--data", type=Path, default=DATA)
    parser.add_argument("--open", action="store_true")
    a = parser.parse_args()
    DATA = a.data
    os.umask(0o077)
    try:
        srv = LocalServer(("127.0.0.1", a.port), Handler)
    except OSError:
        print("端口被占用，请查看原窗口或用 --port 0 启动。")
        sys.exit(1)
    init()
    url = "http://127.0.0.1:%s/" % srv.server_port
    print("印证 · 仅本机访问", url, "\n数据目录", DATA, "\n按 Control+C 停止服务。", flush=True)
    if a.open:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        srv.server_close()
