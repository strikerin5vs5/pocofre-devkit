import io
import http.client
import json
import tempfile
import threading
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import server
import build_kit


class PairingTest(unittest.TestCase):
    def setUp(self):
        self.pc = server.Pairing("192.168.1.2", 8443, "0" * 64)

    def test_one_use_and_credentials(self):
        self.assertIsNone(self.pc.pair("Bearer wrong"))
        qr = json.loads(self.pc.qr())
        self.assertEqual(qr["v"], 1)
        self.assertEqual(qr, json.loads(self.pc.qr()))
        bearer = "Bearer " + qr["nonce"]
        self.assertFalse(self.pc.authorized(bearer))
        token = self.pc.pair(bearer)
        self.assertEqual(len(token), 43)
        self.assertIsNone(self.pc.pair(bearer))
        self.assertTrue(self.pc.authorized("Bearer " + token))
        self.assertNotEqual(qr["nonce"], json.loads(self.pc.qr())["nonce"])

    def test_expiry(self):
        with patch.object(server.time, "time", return_value=1000):
            qr = json.loads(self.pc.qr())
            self.assertEqual(qr["expires"], 1300)
        with patch.object(server.time, "time", return_value=1300):
            self.assertIsNone(self.pc.pair("Bearer " + qr["nonce"]))
            self.assertNotEqual(qr["nonce"], json.loads(self.pc.qr())["nonce"])

    def test_expiring_the_next_code_keeps_an_existing_registration(self):
        with patch.object(server.time, "time", return_value=1000):
            registered = self.pc.pair("Bearer " + json.loads(self.pc.qr())["nonce"])
            pending = json.loads(self.pc.qr())["nonce"]
        with patch.object(server.time, "time", return_value=1301):
            self.assertIsNone(self.pc.pair("Bearer " + pending))
            self.assertNotEqual(pending, json.loads(self.pc.qr())["nonce"])
            self.assertTrue(self.pc.authorized("Bearer " + registered))

    def test_invalid_binding(self):
        for ip, port in (("192.168.1.2", 80), ("0.0.0.0", 8443), ("127.0.0.1", 8443), ("203.0.113.1", 8443)):
            with self.assertRaises(ValueError), server.serving(ip, port):
                self.fail("unexpected server")

    def test_reload_keeps_pairing_and_catches_up_after_pause(self):
        token = self.pc.pair("Bearer " + json.loads(self.pc.qr())["nonce"])
        qr = self.pc.qr()
        self.assertEqual(self.pc.revision_after(0, timeout=0), 0)
        self.assertEqual(self.pc.reload(), 1)
        self.assertEqual(self.pc.reload(), 2)
        self.assertEqual(self.pc.revision_after(0, timeout=0), 2)
        self.assertEqual(self.pc.qr(), qr)
        self.assertTrue(self.pc.authorized("Bearer " + token))

    def test_reload_wakes_all_waiters(self):
        results = []
        workers = [threading.Thread(target=lambda: results.append(self.pc.revision_after(0, 2))) for _ in range(3)]
        for worker in workers:
            worker.start()
        self.pc.reload()
        for worker in workers:
            worker.join(1)
        self.assertEqual([1, 1, 1], results)


class DashboardTest(unittest.TestCase):
    def test_reload_only_from_same_origin_and_never_from_lan_api(self):
        pairing = server.Pairing("192.168.1.2", 8443, "0" * 64)
        for handler in (server.Api, server.Dashboard):
            with server.ThreadingHTTPServer(("127.0.0.1", 0), handler) as local:
                local.pairing = pairing
                thread = threading.Thread(target=local.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)
                thread.start()
                def request(method, path, source=True, marker=True):
                    headers = {}
                    if source:
                        headers["Origin"] = f"http://127.0.0.1:{local.server_port}"
                    if marker:
                        headers["X-PocoFre"] = "1"
                    client = http.client.HTTPConnection("127.0.0.1", local.server_port, timeout=2)
                    try:
                        client.request(method, path, headers=headers)
                        response = client.getresponse()
                        return response.status, response.read()
                    finally:
                        client.close()
                try:
                    if handler == server.Api:
                        self.assertEqual(request("POST", "/reload")[0], 404)
                        self.assertEqual(request("GET", "/v1/reload?after=0")[0], 401)
                    else:
                        self.assertEqual(request("GET", "/reload")[0], 404)
                        self.assertEqual(request("POST", "/reload", source=False)[0], 403)
                        self.assertEqual(request("POST", "/reload", marker=False)[0], 403)
                        with patch.object(server, "tools", side_effect=ValueError):
                            self.assertEqual(request("POST", "/reload")[0], 422)
                        self.assertEqual(pairing.revision_after(), 0)
                        status, body = request("POST", "/reload")
                        self.assertEqual(status, 200)
                        self.assertEqual(json.loads(body)["revision"], 1)
                finally:
                    local.shutdown()
                    thread.join(1)


class PortableKitTest(unittest.TestCase):
    def test_copy_is_self_contained(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "kit.zip"
            build_kit.build(dest)
            with zipfile.ZipFile(dest) as kit:
                self.assertTrue(all(name.startswith("dev_server/") for name in kit.namelist()))
                self.assertFalse(any(".venv" in name or "__pycache__" in name for name in kit.namelist()))
                self.assertTrue(kit.getinfo("dev_server/start_mac.command").external_attr >> 16 & 0o111)
                self.assertIn(b"start.py", kit.read("dev_server/start_windows.cmd"))
                readme = kit.read("dev_server/README.md").decode("utf-8")
                self.assertEqual(kit.read("dev_server/LICENSE.md"), (server.HERE / "LICENSE.md").read_bytes())
                self.assertIn("](LICENSE.md)", readme)
                self.assertIn("docs/dev-environment.svg", readme)
                self.assertIn("dev_server/docs/dev-environment.svg", kit.namelist())
                self.assertIn("docs/guide.pdf", readme)
                self.assertTrue(kit.read("dev_server/docs/guide.pdf").startswith(b"%PDF-"))
                manual = "docs/DEV_SIGN_AI_API_MANUAL.md"
                self.assertIn(f"]({manual})", readme)
                instructions = kit.read("dev_server/README.txt").decode("utf-8")
                self.assertIn(manual, instructions)
                self.assertIn("LICENSE.md", instructions)
                api_doc = kit.read("dev_server/" + manual).decode("utf-8")
                self.assertIn("window.onRecognitionResult", api_doc)
                self.assertIn("](../LICENSE.md)", api_doc)
                kit.extractall(Path(tmp) / "別の PC")
            clone = Path(tmp) / "別の PC" / "dev_server"
            entries = server.tools(clone, clone / "tools.json")
            self.assertTrue(server.catalogue(clone, entries)[0]["icon"])
            with zipfile.ZipFile(io.BytesIO(server.package(clone, entries["exsample1"]))) as demo:
                self.assertIn("shared/fuzzy-match.js", demo.namelist())
                self.assertIn("exsample1/assets/img/shinkansen.png", demo.namelist())
                self.assertIn("exsample1/app.js", demo.namelist())


class AssetsTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for name in ("demo/index.html", "demo/app.js", "demo/img.png", "demo/.cache.json", "demo/.git/hook.js",
                     "demo/data/private.json", "demo/dev.py", "shared/use.js", "shared/other.js", "other/index.html"):
            file = self.root / name
            file.parent.mkdir(exist_ok=True, parents=True)
            file.write_text(name)
        self.entry = dict(id="demo", name="見本", icon="demo/img.png", shared=["shared/use.js"])
        self.config = self.root / "tools.json"

    def test_only_selected_files_and_reread(self):
        self.config.write_text(json.dumps([self.entry]))
        demo = server.tools(self.root, self.config)["demo"]
        for change in ("first", "updated"):
            (self.root / "demo/app.js").write_text(change)
            with zipfile.ZipFile(io.BytesIO(server.package(self.root, demo))) as archive:
                self.assertEqual(set(archive.namelist()), {"demo/index.html", "demo/app.js", "demo/img.png", "shared/use.js"})
                self.assertEqual(archive.read("demo/app.js"), change.encode())

    def test_private_and_invalid_paths(self):
        for key, value in (("id", "../other"), ("id", "shared"), ("icon", "../demo/img.png"),
                           ("shared", ["shared/../other/index.html"]), ("shared", ["other/index.html"])):
            self.config.write_text(json.dumps([dict(self.entry, **{key: value})]))
            with self.assertRaises(ValueError):
                server.tools(self.root, self.config)

    def test_symlink_rejected(self):
        link = self.root / "demo/extra.html"
        try:
            link.symlink_to(self.root / "other/index.html")
        except OSError:
            self.skipTest("symlinks unavailable")
        with self.assertRaises(ValueError):
            server.package(self.root, self.entry)

    def test_size_limit(self):
        with patch.object(server, "MAX_SIZE", 16), self.assertRaises(ValueError):
            server.package(self.root, self.entry)


if __name__ == "__main__":
    unittest.main()
