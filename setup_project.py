"""One-step setup after cloning.

    python setup_project.py                        # uses ceat-assets.zip from this folder (or the one above)
    python setup_project.py --assets path/to.zip
    python setup_project.py --extras               # also notebooks and legacy trial script packages

It unpacks the data and model files (checksum-verified), creates .venv, installs the Python and web packages and
writes ui/.env.local with a new session secret. Safe to run again: existing files are kept.
"""

import argparse
import hashlib
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import venv
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MANIFEST = ROOT / "assets.manifest.json"
VENV_PYTHON = ROOT / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def fail(message):
    sys.exit(f"\nSetup stopped: {message}")


def check_tools():
    if not (3, 10) <= sys.version_info[:2] <= (3, 12):
        fail(f"Python 3.10 to 3.12 is needed (tested with 3.10); this is {sys.version.split()[0]}.")
    node, npm = shutil.which("node"), shutil.which("npm")
    if not node or not npm:
        fail("Node.js 20 or newer is needed (https://nodejs.org).")
    major = int(re.match(r"v(\d+)", subprocess.check_output([node, "--version"], text=True)).group(1))
    if major < 20:
        fail(f"Node.js 20 or newer is needed; this is {major}.")
    return npm


def unpack_assets(path):
    """Writes every missing data and model file listed in the manifest, after checking its sha256."""
    expected = json.loads(MANIFEST.read_text(encoding="utf-8"))["files"]
    missing = [name for name in expected if not (ROOT / name).exists()]
    if not missing:
        print("Data and model files are already present.")
        return
    candidates = [Path(path)] if path else [ROOT / "ceat-assets.zip", ROOT.parent / "ceat-assets.zip"]
    archive = next((p for p in candidates if p.is_file()), None)
    if archive is None:
        fail(f"{len(missing)} data/model files are missing and ceat-assets.zip was not found.\n"
             "Get it from the project owner, put it in this folder and run setup again.")
    with zipfile.ZipFile(archive) as z:
        names = set(z.namelist())
        absent = [n for n in missing if n not in names]
        if absent:
            fail(f"{archive.name} does not contain: {', '.join(absent[:5])}")
        for name in missing:
            data = z.read(name)
            if hashlib.sha256(data).hexdigest() != expected[name]:
                fail(f"{name} in {archive.name} does not match its recorded checksum. Do not use this zip.")
            target = ROOT / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
    print(f"Unpacked {len(missing)} files from {archive.name}.")


def python_packages(extras):
    if not VENV_PYTHON.exists():
        print("Creating .venv")
        venv.create(ROOT / ".venv", with_pip=True)
    requirements = ["requirements.txt"] + (["requirements-extra.txt"] if extras else [])
    args = [str(VENV_PYTHON), "-m", "pip", "install", "--disable-pip-version-check"]
    for r in requirements:
        args += ["-r", r]
    subprocess.run(args, cwd=ROOT, check=True)


def env_file():
    target = ROOT / "ui" / ".env.local"
    if target.exists():
        print("ui/.env.local exists and was not changed.")
        return
    text = (ROOT / "ui" / ".env.example").read_text(encoding="utf-8")
    text, count = re.subn(r"^SLR_SESSION_SECRET=.*$", f"SLR_SESSION_SECRET={secrets.token_urlsafe(48)}", text, flags=re.M)
    if count != 1:
        fail("ui/.env.example has no SLR_SESSION_SECRET line.")
    target.write_text(text, encoding="utf-8")
    print("Wrote ui/.env.local with a new session secret.")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--assets", help="path to ceat-assets.zip")
    parser.add_argument("--extras", action="store_true", help="also install requirements-extra.txt")
    args = parser.parse_args()

    npm = check_tools()
    unpack_assets(args.assets)
    python_packages(args.extras)
    subprocess.run([npm, "ci", "--no-fund", "--no-audit"], cwd=ROOT / "ui", check=True)
    env_file()
    print("\nSetup complete. Start the app with:  python run.py")


if __name__ == "__main__":
    main()
