"""Runs the project after `python setup_project.py`.

    python run.py                                   # web app at http://localhost:3000 (demo sign-in on)
    python run.py prod                              # production build and start (demo sign-in off)
    python run.py test                              # service tests
    python run.py predict deflection in.csv out.csv # or: predict endurance ...
    python run.py train deflection                  # retrain and publish (about an hour)
    python run.py train endurance                   # retrain and publish
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PYTHON = ROOT / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
ENV = dict(os.environ, PYTHONIOENCODING="utf-8")

STEPS = {
    "deflection": ["training/deflection/d1_audit_eda.py", "training/deflection/d2_screen.py",
                   "training/deflection/d3_tune_final.py"],
    "endurance": ["training/endurance/train.py"],
}
PREDICT = {"deflection": "training/deflection/predict.py", "endurance": "training/endurance/predictor.py"}


def python(*args):
    result = subprocess.run([str(PYTHON), "-W", "ignore", *args], cwd=ROOT, env=ENV)
    if result.returncode:
        sys.exit(result.returncode)


def npm(*args):
    sys.exit(subprocess.run([shutil.which("npm"), *args], cwd=ROOT / "ui", env=ENV).returncode)


def main(argv):
    if not PYTHON.exists() or not (ROOT / "ui" / "node_modules").exists():
        sys.exit("Run `python setup_project.py` first.")
    command, rest = (argv[0], argv[1:]) if argv else ("app", [])
    if command == "app":
        npm("run", "dev")
    elif command == "prod":
        if subprocess.run([shutil.which("npm"), "run", "build"], cwd=ROOT / "ui", env=ENV).returncode:
            sys.exit(1)
        npm("start")
    elif command == "test":
        python("tests/run_all.py")
    elif command == "predict" and len(rest) >= 2 and rest[0] in PREDICT:
        python(PREDICT[rest[0]], *[str(Path(p).resolve()) for p in rest[1:]])
    elif command == "train" and len(rest) == 1 and rest[0] in STEPS:
        for step in STEPS[rest[0]]:
            print(f"=== {step}", flush=True)
            python(step)
        python("scripts/publish_model.py", rest[0])
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
