"""Serve explicitly selected static PocoFre tools, never the web publishing tree."""
from __future__ import annotations

import argparse
import base64
import contextlib
import datetime as dt
import io
import ipaddress
import json
import re
import secrets
import socket
import ssl
import tempfile
import threading
import time
import webbrowser
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import segno
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

HERE = Path(__file__).resolve().parent
ROOT = HERE
CONFIG = HERE / "tools.json"
NETWORKS = tuple(map(ipaddress.ip_network, ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")))
SUFFIXES = {".html", ".js", ".mjs", ".css", ".json", ".png", ".jpeg", ".jpg", ".webp",
            ".gif", ".svg", ".mp3", ".ogg", ".wav", ".mp4", ".woff", ".woff2", ".wasm"}
MAX_SIZE = 32 * 1024 * 1024


def local_address() -> str:
    # UDP connect determines the selected interface without sending a packet.
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        try:
            sock.connect(("192.0.2.1", 9))
            ip = sock.getsockname()[0]
            if any(ipaddress.ip_address(ip) in block for block in NETWORKS):
                return ip
        except OSError:
            pass
    with contextlib.suppress(OSError):
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if any(ipaddress.ip_address(ip) in block for block in NETWORKS):
                return ip
    raise ValueError("Wi-Fiに接続し、必要に応じて --host でPCのLANアドレスを指定してください。")


def asset(root: Path, path: str) -> Path:
    parts = path.split("/")
    if not all(p and not p.startswith(".") and "\\" not in p and ":" not in p and p.isprintable() for p in parts):
        raise ValueError("ファイル名を確認してください。")
    file = root
    for part in parts:
        file = file / part
        if file.is_symlink() or (hasattr(file, "is_junction") and file.is_junction()):
            raise ValueError("リンクは配信できません。")
    if not file.is_file() or file.suffix.lower() not in SUFFIXES:
        raise ValueError("配信対象のファイルが見つかりません。")
    return file


def tools(root: Path, config: Path) -> dict:
    entries = json.loads(config.read_text("utf-8"))
    if not isinstance(entries, list) or not 1 <= len(entries) <= 12:
        raise ValueError("ツールは1〜12件で指定してください。")
    result = {}
    for entry in entries:
        key, name, icon = entry["id"], entry["name"], entry["icon"]
        if not re.fullmatch(r"[a-zA-Z0-9_-]{1,48}", key) or key in result or key == "shared":
            raise ValueError("ツールIDが重複しているか不正です。")
        if not isinstance(name, str) or not name.strip() or len(name) > 40 or any(ord(c) < 32 for c in name):
            raise ValueError("ツール名を確認してください。")
        asset(root, key + "/index.html")
        picture = asset(root, icon)
        if picture.stat().st_size > 256 * 1024 or picture.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp"}:
            raise ValueError("アイコンには256 KB以内のPNG、JPEG、WebPを指定してください。")
        shared = entry.get("shared", [])
        if not isinstance(shared, list):
            raise ValueError("shared は配列で指定してください。")
        for file in shared:
            if not isinstance(file, str) or not file.startswith("shared/"):
                raise ValueError("共通ファイルはshared/以下に置いてください。")
            asset(root, file)
        result[key] = entry
    return result


def catalogue(root: Path, entries: dict) -> list:
    return [dict(id=k, name=e["name"], icon=base64.b64encode(asset(root, e["icon"]).read_bytes()).decode())
            for k, e in entries.items()]


def package(root: Path, entry: dict) -> bytes:
    # The request cannot supply a file path. Rebuild at each launch/reload.
    folder = root / entry["id"]
    paths = list(entry.get("shared", []))
    for f in folder.rglob("*"):
        rel = f.relative_to(root)
        if any(p.startswith(".") or p in {"node_modules", "data", "old", "__pycache__"} for p in rel.parts):
            continue
        if f.is_file() and f.suffix.lower() in SUFFIXES:
            paths.append(rel.as_posix())
    if len(paths) > 512:
        raise ValueError("ファイル数は512個以内にしてください。")
    total = 0
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_STORED) as archive:
        for name in sorted(set(paths)):
            file = asset(root, name)
            total += file.stat().st_size
            if total > MAX_SIZE:
                raise ValueError("ツールのサイズが32 MBを超えています。")
            archive.write(file, name)
    return buf.getvalue()


def tls_context(host: str):
    key = ec.generate_private_key(ec.SECP256R1())
    subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "PocoFre Dev")])
    now = dt.datetime.now(dt.timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(subject).issuer_name(subject)
            .public_key(key.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(now - dt.timedelta(minutes=10)).not_valid_after(now + dt.timedelta(days=7))
            .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address(host))]), False)
            .sign(key, hashes.SHA256()))
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    with tempfile.TemporaryDirectory() as folder:
        pem = Path(folder) / "server.pem"
        pem.write_bytes(cert.public_bytes(serialization.Encoding.PEM) + key.private_bytes(
            serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
        ctx.load_cert_chain(str(pem))
    return ctx, cert.fingerprint(hashes.SHA256()).hex()


class Pairing:
    def __init__(self, host, port, pin):
        self.address = dict(v=1, host=host, port=port, pin=pin)
        self.lock = threading.Condition()
        self.sessions = set()
        self.expiry = 0
        self.revision = 0

    def qr(self):
        with self.lock:
            if time.time() >= self.expiry:
                self.nonce = secrets.token_urlsafe(24)
                self.expiry = int(time.time()) + 300
            return json.dumps(dict(**self.address, nonce=self.nonce, expires=self.expiry), separators=(",", ":"))

    def pair(self, auth):
        with self.lock:
            if time.time() >= self.expiry or not auth.isascii() or not secrets.compare_digest(auth, "Bearer " + self.nonce):
                return None
            self.expiry = 0
            session = secrets.token_urlsafe(32)
            self.sessions.add("Bearer " + session)
            return session

    def authorized(self, auth):
        with self.lock:
            return auth in self.sessions

    def reload(self):
        with self.lock:
            self.revision += 1
            self.lock.notify_all()
            return self.revision

    def revision_after(self, after=None, timeout=8):
        # Compare before waiting so an edit during a download or backgrounding isn't lost.
        with self.lock:
            if after is not None:
                self.lock.wait_for(lambda: self.revision != after, timeout)
            return self.revision


class Handler(BaseHTTPRequestHandler):
    def handle(self):
        # A certificate mismatch or closing a tool mid-transfer ends just this connection.
        with contextlib.suppress(ConnectionError, TimeoutError, ssl.SSLError):
            super().handle()

    def log_message(self, *args):
        pass  # No client addresses, request URLs, or authentication values in logs.

    def reply(self, value=b"", mime="application/json", status=200, revision=None):
        if not isinstance(value, bytes):
            value = json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(value)))
        if revision is not None:
            self.send_header("X-PocoFre-Revision", str(revision))
        # BaseHTTPRequestHandler serves one request per connection in HTTP/1.0 mode.
        self.send_header("Connection", "close")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(value)


class Api(Handler):
    def do_POST(self):
        if self.path != "/v1/pair":
            return self.reply(status=404)
        token = self.server.pairing.pair(self.headers.get("Authorization", ""))
        if not token:
            return self.reply(status=401)
        self.reply(dict(v=1, token=token))
        print("スマホと接続しました。手話ツールの一番下に「開発ツール」が表示されます。", flush=True)

    def do_GET(self):
        pairing = self.server.pairing
        if not pairing.authorized(self.headers.get("Authorization")):
            return self.reply(status=401)
        match = re.fullmatch(r"/v1/reload\?after=([0-9]{1,18})", self.path)
        if match:
            return self.reply(dict(v=1, revision=pairing.revision_after(int(match[1]))))
        # Capture the revision before reading files. A concurrent click triggers another fetch.
        revision = pairing.revision_after()
        try:
            entries = tools(ROOT, CONFIG)
            if self.path == "/v1/tools":
                return self.reply(dict(v=1, tools=catalogue(ROOT, entries)), revision=revision)
            key = self.path.removeprefix("/v1/packages/")
            if self.path == "/v1/packages/" + key and key in entries:
                return self.reply(package(ROOT, entries[key]), "application/zip", revision=revision)
            return self.reply(status=404)
        except (OSError, ValueError, TypeError, KeyError) as exc:
            print("ツールを読み込めません。", exc, flush=True)
            return self.reply(status=422)


class Dashboard(Handler):
    def do_POST(self):
        host = f"127.0.0.1:{self.server.server_port}"
        if (self.headers.get("Host") != host or self.headers.get("Origin") != f"http://{host}"
                or self.headers.get("X-PocoFre") != "1"):
            return self.reply(status=403)
        if self.path != "/reload":
            return self.reply(status=404)
        try:
            tools(ROOT, CONFIG)
        except (OSError, ValueError, TypeError, KeyError):
            return self.reply(dict(error="tools.json、アイコン、ツールのファイルを確認してください。"), status=422)
        return self.reply(dict(revision=self.server.pairing.reload()))

    def do_GET(self):
        if self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}":
            return self.reply(status=403)
        if self.path == "/":
            return self.reply((HERE / "connect.html").read_bytes(), "text/html; charset=utf-8")
        if self.path == "/connection" and self.headers.get("X-PocoFre") == "1":
            pairing = self.server.pairing
            data = pairing.qr()
            image = segno.make(data, error="m", micro=False).png_data_uri(scale=9)
            return self.reply(dict(qr=image, host=pairing.address["host"], port=pairing.address["port"],
                                   expires=pairing.expiry, connected=len(pairing.sessions), reloadSupported=True))
        self.reply(status=404)


class SecureServer(ThreadingHTTPServer):
    def get_request(self):
        sock, address = super().get_request()
        sock.settimeout(12)
        return self.ctx.wrap_socket(sock, server_side=True, do_handshake_on_connect=False), address


@contextlib.contextmanager
def serving(host, port=0):
    if port and not 1024 <= port <= 65535:
        raise ValueError("ポートは1024〜65535で指定してください。")
    if not any(ipaddress.IPv4Address(host) in block for block in NETWORKS):
        raise ValueError("PCのWi-FiのプライベートIPv4アドレスを --host で指定してください。")
    ctx, pin = tls_context(host)
    with SecureServer((host, port), Api) as api, ThreadingHTTPServer(("127.0.0.1", 0), Dashboard) as dashboard:
        api.ctx = ctx
        api.pairing = dashboard.pairing = Pairing(host, api.server_port, pin)
        for server in (api, dashboard):
            threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            yield api, dashboard
        finally:
            dashboard.shutdown()
            api.shutdown()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", help="開発PCのLANアドレス（通常は自動選択）")
    parser.add_argument("--port", default=0, type=int)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    tools(ROOT, CONFIG)
    with serving(args.host or local_address(), args.port) as (api, dashboard):
        url = f"http://127.0.0.1:{dashboard.server_port}/"
        print(f"ぽこフレ 開発環境　接続用QRコード → {url}\n終了するには Ctrl+C を押してください。", flush=True)
        if not args.no_browser:
            webbrowser.open(url)
        threading.Event().wait()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n開発サーバーを停止しました。")
    except (OSError, ValueError, TypeError, KeyError) as exc:
        raise SystemExit(f"開発サーバーを起動できません。{exc}")
