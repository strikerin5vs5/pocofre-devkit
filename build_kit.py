"""Create a standalone dev_server ZIP with the demo, launchers and declared assets."""
import io
import json
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from server import CONFIG, HERE, ROOT, asset, package, tools


def build(destination):
    example = tools(ROOT, CONFIG)["exsample1"]
    with ZipFile(io.BytesIO(package(ROOT, example))) as sample, ZipFile(destination, "w", ZIP_DEFLATED) as kit:
        root = "dev_server/"
        for filename in ("server.py", "start.py", "connect.html", "requirements.txt",
                         "start_mac.command", "start_windows.cmd",
                         "LICENSE.md", "README.md", "docs/dev-environment.svg", "docs/guide.pdf", "README.txt",
                         "docs/DEV_SIGN_AI_API_MANUAL.md"):
            kit.write(HERE / filename, root + filename)
        kit.writestr(root + "tools.json", json.dumps([example], ensure_ascii=False, indent=2) + "\n")
        for path in sample.namelist():
            kit.writestr(root + path, sample.read(path))
        if example["icon"] not in sample.namelist():
            kit.write(asset(ROOT, example["icon"]), root + example["icon"])


if __name__ == "__main__":
    build(Path(sys.argv[1]))
