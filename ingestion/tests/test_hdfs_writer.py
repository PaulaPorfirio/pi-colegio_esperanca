import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

from src.hdfs_writer import HdfsError, HdfsWriter


class FakeWebHdfs(BaseHTTPRequestHandler):
    """Simula o NameNode (redireciona CREATE) e o DataNode (grava) na mesma porta."""
    files, dirs = {}, set()
    fail_namenode = False

    def log_message(self, *a):
        pass

    def _send(self, code, body=b"", headers=None):
        self.send_response(code)
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_PUT(self):
        url = urlparse(self.path)
        q = parse_qs(url.query)
        path = url.path.replace("/webhdfs/v1", "", 1)
        if FakeWebHdfs.fail_namenode:
            return self._send(403, b'{"RemoteException":{"exception":"SafeModeException"}}')
        if q["op"][0] == "MKDIRS":
            FakeWebHdfs.dirs.add(path)
            return self._send(200, b'{"boolean":true}')
        if q["op"][0] == "CREATE" and "datanode" not in q:
            loc = f"http://127.0.0.1:{self.server.server_port}{url.path}?op=CREATE&datanode=true"
            return self._send(307, headers={"Location": loc})
        length = int(self.headers.get("Content-Length", 0))
        FakeWebHdfs.files[path] = self.rfile.read(length)
        self._send(201)


class HdfsWriterTests(unittest.TestCase):
    def setUp(self):
        FakeWebHdfs.files, FakeWebHdfs.dirs, FakeWebHdfs.fail_namenode = {}, set(), False
        self.server = HTTPServer(("127.0.0.1", 0), FakeWebHdfs)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.writer = HdfsWriter(f"http://127.0.0.1:{self.server.server_port}", user="hadoop", timeout=5)

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()

    def test_write_batch(self):
        path = self.writer.write_batch("/data/bronze/bluesky/posts", "2026-11-17", ['{"a":1}', '{"a":2}'])
        self.assertIn("/data/bronze/bluesky/posts/dt=2026-11-17", FakeWebHdfs.dirs)
        self.assertTrue(path.startswith("/data/bronze/bluesky/posts/dt=2026-11-17/part-"))
        self.assertEqual(FakeWebHdfs.files[path], b'{"a":1}\n{"a":2}\n')
        self.assertEqual([json.loads(x) for x in FakeWebHdfs.files[path].decode().splitlines()], [{"a": 1}, {"a": 2}])

    def test_arquivos_distintos_por_lote(self):
        p1 = self.writer.write_batch("/b", "2026-11-17", ["x"])
        p2 = self.writer.write_batch("/b", "2026-11-17", ["y"])
        self.assertNotEqual(p1, p2)

    def test_erro_do_namenode(self):
        FakeWebHdfs.fail_namenode = True
        with self.assertRaises(HdfsError):
            self.writer.write_batch("/b", "2026-11-17", ["x"])


if __name__ == "__main__":
    unittest.main()
