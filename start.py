"""Start the bundled server without storing an OS-specific virtualenv in the shared folder."""
import hashlib
import os
import platform
import subprocess
import sys
import venv
from pathlib import Path

HERE = Path(__file__).resolve().parent
REQUIREMENTS = HERE / "requirements.txt"


def environment_path():
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Caches"
    else:
        base = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    version = f"{sys.version_info.major}.{sys.version_info.minor}"
    digest = hashlib.sha256(REQUIREMENTS.read_bytes()).hexdigest()[:12]
    return base / "PocoFre" / "dev_server" / f"py{version}-{platform.machine()}-{digest}"


def main():
    if sys.version_info < (3, 9, 2):
        raise SystemExit("Python 3.9.2 以降をインストールしてください。")
    env = environment_path()
    python = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not python.is_file():
        print("このPCのユーザー専用のPython環境を準備しています…", flush=True)
        venv.create(env, with_pip=True)
    if subprocess.run([str(python), "-I", "-c", "import segno, cryptography"],
                      stderr=subprocess.DEVNULL).returncode:
        print("ライブラリをインストールします。初回はインターネット接続が必要です。", flush=True)
        subprocess.run([str(python), "-I", "-m", "pip", "install", "--disable-pip-version-check",
                        "-r", str(REQUIREMENTS)], check=True)
    args = [str(python), "-I", "-B", "-X", "utf8", str(HERE / "server.py"), *sys.argv[1:]]
    if os.name == "nt":
        return subprocess.call(args)
    os.execv(args[0], args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(0)
    except (OSError, subprocess.CalledProcessError) as exc:
        raise SystemExit(f"開発環境の準備に失敗しました。Pythonとネットワークの設定を確認してください。\n{exc}")
