"""For the project owner: packs the data and model files that are kept out of git into ceat-assets.zip (ignored by git) and
records their checksums in assets.manifest.json (commit that file). Share the zip privately.

    python scripts/make_assets.py
"""

import hashlib
import json
import subprocess
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    listed = subprocess.check_output(["git", "ls-files", "-z", "-o", "-i", "--exclude-standard", "--", "data", "models", "reports"],
                                     cwd=ROOT).decode("utf-8").split("\0")
    names = sorted(n for n in listed if n and "__pycache__" not in n and not n.endswith((".log", ".txt", ".zip")))
    out = ROOT / "ceat-assets.zip"
    checksums = {}
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name in names:
            data = (ROOT / name).read_bytes()
            checksums[name] = hashlib.sha256(data).hexdigest()
            z.writestr(name, data)
    (ROOT / "assets.manifest.json").write_text(json.dumps({"files": checksums}, indent=1) + "\n", encoding="utf-8")
    print(f"{len(names)} files -> {out} ({out.stat().st_size / 1048576:.0f} MB)")


if __name__ == "__main__":
    main()
