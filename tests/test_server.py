"""印证服务层验收。运行 python3 -B -m unittest discover -s tests -p test_server.py -v

每项使用新建的临时 SQLite 数据库。仅将 OCR 结果和排队改为可控输入，
实际使用入库、写副本、标识解析、读取、登记、导出及请求分派函数。
不监听网络端口，不访问个人作品库；识别准确率由 test_ocr.py 单独检验。
"""

from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import metadata
import server
from test_metadata import JPEG, PNG


def declaration(image_id, **values):
    fields = dict(
        id=image_id, authorized=True, producer="Example-Studio", content_id="DEMO-25-001", label="1"
    )
    fields.update(values)
    return fields


def material(**values):
    item = dict.fromkeys(server.FIELDS, "")
    item.update(material="江滩照片", kind="自摄", source="原创底片", license="本人持有")
    item.update(values)
    return item


class StorageTests(unittest.TestCase):
    def setUp(self):
        sandbox = tempfile.TemporaryDirectory(prefix="yz-25-test-")
        self.addCleanup(sandbox.cleanup)
        root = Path(sandbox.name)
        (root / "samples").mkdir()
        (root / "samples/01.png").write_bytes(PNG)
        (root / "samples/02.jpg").write_bytes(JPEG)
        patch = mock.patch.multiple(server, ROOT=root, DATA=root / "isolated", POOL=mock.Mock())
        patch.start()
        self.addCleanup(patch.stop)
        server.init()
        self.bid = server.act("batch", {"name": "单元测试 · 临时批次"})["batch"]

    def add(self, data=PNG, name="测试.png", status="no", matches=None):
        with server.db() as conn:
            image_id = server.add(conn, self.bid, name, data)
        if status is not None:
            self.scan(image_id, status, matches)
        return image_id

    def scan(self, image_id, status, matches=None):
        answer = dict(status=status, matches=matches or [], lines=[], reason="测试用 OCR 输出")
        with mock.patch.object(server.ocr, "detect", return_value=answer):
            server.scan(image_id)

    def row(self, image_id):
        with server.db() as conn:
            return dict(conn.execute("SELECT * FROM works WHERE id=?", (image_id,)).fetchone())

    def route(self, path, body=None):
        # 直接分派内存请求，不调用 Handler 的 socket 构造器、不绑定端口。
        h = object.__new__(server.Handler)
        h.server = SimpleNamespace(server_port=18225)
        h.command = "GET" if body is None else "POST"
        h.path = path
        h.headers = {
            "Host": "127.0.0.1:18225",
            "Origin": "http://127.0.0.1:18225",
            "Content-Length": str(len(body or b"")),
            "X-Desk": server.TOKEN,
        }
        h.rfile = io.BytesIO(body or b"")
        h.reply = mock.Mock()
        h.do_GET()
        h.reply.assert_called_once()
        args, kwargs = h.reply.call_args
        return args[0], kwargs.get("code", 200)

    def test_existing_declaration_is_read_only(self):
        existing = metadata.embed(JPEG, "Existing-Producer", "Original-7", "2")
        i = self.add(existing, "原件.jpg")
        before = self.row(i)
        self.assertEqual(json.loads(before["meta"])["state"], "present")
        self.assertFalse(json.loads(before["meta"])["writable"])
        with self.assertRaises(ValueError):
            server.act("embed", declaration(i))
        self.assertEqual(self.row(i), before)
        self.assertEqual(self.route("/image?id=%d" % i), (existing, 200))
        self.assertEqual(self.route("/download?id=%d" % i)[1], 400)

    def test_authorization_and_image_decoding_required(self):
        i = self.add(status=None)
        with self.assertRaises(ValueError):
            server.act("embed", declaration(i))
        self.scan(i, "error")
        with self.assertRaises(ValueError):
            server.act("embed", declaration(i))
        self.scan(i, "no")
        for consent in (False, None, 1, "true"):
            with self.subTest(consent=consent), self.assertRaises(ValueError):
                server.act("embed", declaration(i, authorized=consent))
        with self.assertRaises(ValueError):
            server.act("read", {"id": i})
        self.assertIsNone(self.row(i)["output"])
        self.assertIsNone(self.row(i)["copy"])

    def test_write_read_download_and_restart(self):
        for data, name in ((PNG, "平面.png"), (JPEG, "平面.jpg")):
            with self.subTest(image=name):
                i = self.add(data, name)
                server.act("embed", declaration(i, content_id="JOB-" + str(i), label="3"))
                row = self.row(i)
                output = json.loads(row["output"])
                self.assertEqual(row["original"], data)
                self.assertNotEqual(row["copy"], data)
                self.assertEqual(output["digest"], hashlib.sha256(row["copy"]).hexdigest())
                self.assertEqual(output["size"], len(row["copy"]))
                readback = metadata.inspect_image(row["copy"])
                self.assertEqual(output["meta"], readback)
                record = readback["records"][0]
                self.assertEqual(record["Label"], "3")
                self.assertEqual(record["ProduceID"], "JOB-" + str(i))
                self.assertEqual(record["ContentProducer"], "Example-Studio")
                server.init()  # 在同一临时目录重新初始化，验证持久化与样本不重复。
                self.assertTrue(server.act("read", {"id": i})["ok"])
                self.assertEqual(self.route("/download?id=%d" % i), (row["copy"], 200))
                self.assertEqual(self.route("/image?id=%d" % i), (data, 200))
                with self.assertRaises(ValueError):
                    server.act("embed", declaration(i, content_id="DIFFERENT"))
                self.assertEqual(self.row(i), row)
        self.assertEqual(len(server.snapshot(1)["items"]), 2)
        self.assertEqual(len(server.snapshot(self.bid)["items"]), 2)
        events = [entry["event"] for entry in server.snapshot(self.bid)["logs"]]
        self.assertEqual(events.count("复验一致"), 2)
        self.assertEqual(events.count("写入并读回"), 2)

    def test_crosscheck_detects_mismatched_stored_copy(self):
        i = self.add()
        server.act("embed", declaration(i))
        # 临时库中模拟两份合法副本放错位置。读取和下载都应拒绝。
        different = metadata.embed(PNG, "Another", "DIFFERENT")
        with server.db() as conn:
            conn.execute("UPDATE works SET copy=? WHERE id=?", (different, i))
        with self.assertRaises(ValueError):
            server.act("read", {"id": i})
        self.assertEqual(self.route("/download?id=%d" % i)[1], 400)
        self.assertEqual(self.route("/image?id=%d" % i), (PNG, 200))

    def test_parallel_submit_has_one_winner(self):
        i = self.add()

        def submit(content_id):
            try:
                server.act("embed", declaration(i, content_id=content_id))
                return content_id
            except ValueError:
                return None

        with ThreadPoolExecutor(max_workers=2) as workers:
            successes = [x for x in workers.map(submit, ("LEFT", "RIGHT")) if x]
        self.assertEqual(len(successes), 1)
        actual = metadata.inspect_image(self.row(i)["copy"])["records"][0]["ProduceID"]
        self.assertEqual(actual, successes[0])

    def test_multiple_sources_csv_and_json(self):
        i = self.add(name="=测试.png", status="yes", matches=[{"text": "+AI 生成"}])
        other = self.add(JPEG, "普通.jpg")
        server.act("review", {"id": i, "value": "no"})
        server.act("embed", declaration(i))
        materials = [
            material(owner="@作者", proof="档案 1", scope="展览", note='江岸，江滩\n含"双引号"'),
            material(
                material="-配乐封面",
                kind="合作创作",
                owner="＋制作人",
                source="=资料库",
                license="授权待核实",
                proof="合同，第2页",
                model="＠模型",
                note="=1+1",
            ),
        ]
        server.act("save", dict(id=i, materials=materials))
        server.init()
        raw = server.sheet(self.bid, "csv")
        self.assertTrue(raw.startswith(b"\xef\xbb\xbf"))
        rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline="")))
        self.assertEqual([int(r["作品序号"]) for r in rows], [i, i, other])
        self.assertEqual(rows[0]["文件名"], "'=测试.png")
        self.assertEqual(rows[0]["文字证据"], "'+AI 生成")
        self.assertEqual(rows[0]["权利人"], "'@作者")
        self.assertEqual(rows[0]["备注"], materials[0]["note"])
        self.assertEqual(rows[0]["自动判读"], "有标识")
        self.assertEqual(rows[0]["显式结论"], "未检出")
        self.assertEqual(rows[1]["来源"], "'=资料库")
        self.assertEqual(rows[1]["素材名称"], "'-配乐封面")
        self.assertEqual(rows[1]["权利人"], "'＋制作人")
        self.assertEqual(rows[1]["模型与版本"], "'＠模型")
        self.assertEqual(rows[1]["备注"], "'=1+1")
        self.assertEqual(rows[2]["授权状态"], "未登记")
        exported = json.loads(server.sheet(self.bid, "json"))
        self.assertFalse(exported["sample"])
        self.assertEqual(exported["batch"], self.bid)
        self.assertEqual(len(exported["works"]), 2)
        first, second = exported["works"]
        self.assertEqual(first["name"], "=测试.png")
        self.assertEqual(first["materials"], materials)
        self.assertEqual(first["output"]["digest"], rows[0]["副本SHA256"])
        self.assertEqual(first["output"]["meta"]["records"], json.loads(rows[1]["副本读回JSON"]))
        self.assertEqual(second["materials"], [])
        self.assertNotIn("original", first)
        self.assertNotIn("copy", first)
        self.assertTrue(json.loads(server.sheet(1, "json"))["sample"])

    def test_bad_registration_preserves_valid_entries(self):
        i = self.add()
        valid = [material()]
        server.act("save", {"id": i, "materials": valid})
        for bad in (
            [],
            [material(source="  ")],
            [material(), material(kind="")],
            [material(note="a" * 501)],
            [material()] * 31,
        ):
            with self.assertRaises(ValueError):
                server.act("save", {"id": i, "materials": bad})
            self.assertEqual(json.loads(self.row(i)["materials"]), valid)

    def test_invalid_json_types_do_not_count_as_filled_fields(self):
        i = self.add()
        valid = [material()]
        server.act("save", {"id": i, "materials": valid})
        # 缺项不能被 str(None)、str({}) 等隐式转换为已获得授权。
        for value in (None, {}, False, 1, []):
            with self.subTest(value=value):
                data = json.dumps({"id": i, "materials": [material(license=value)]}).encode()
                self.assertEqual(self.route("/api/save", data)[1], 400)
                self.assertEqual(json.loads(self.row(i)["materials"]), valid)
        for item in (None, [], "text", material(proof=False)):
            with self.assertRaises(ValueError):
                server.act("save", {"id": i, "materials": [item]})
            self.assertEqual(json.loads(self.row(i)["materials"]), valid)

    def test_import_batch_isolation(self):
        self.assertEqual(self.route("/api/import?batch=1&name=image.png", PNG)[1], 400)
        route = "/api/import?batch=%d&name=image.png" % self.bid
        self.assertEqual(self.route(route, b"not an image")[1], 400)
        self.assertEqual(server.snapshot(self.bid)["items"], [])
        result, code = self.route(route, PNG)
        self.assertEqual(code, 200)
        self.assertEqual(self.row(result["id"])["original"], PNG)
        self.assertEqual(len(server.snapshot(self.bid)["items"]), 1)
        self.assertEqual(len(server.snapshot(1)["items"]), 2)


if __name__ == "__main__":
    unittest.main()
