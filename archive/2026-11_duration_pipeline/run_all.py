"""Runs the whole experiment in order. Step 4 scores the hold-out and increments its evaluation counter."""

import importlib
import sys
import time
import warnings

warnings.filterwarnings("ignore")
STEPS = ["s01_audit_and_clean", "s02_eda", "s03_experiments", "s04_final_holdout", "s05_explain", "s06_feature_table"]

if __name__ == "__main__":
    start = sys.argv[1] if len(sys.argv) > 1 else STEPS[0]
    for step in STEPS[STEPS.index(start):]:
        t = time.time()
        print(f"\n=== {step} ===", flush=True)
        importlib.import_module(step).main()
        print(f"=== {step}: {time.time() - t:.0f} s", flush=True)
