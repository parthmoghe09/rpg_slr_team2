"""Assembles ENDURANCE_GROUND_TRUTH_AUDIT.md from report_body.md and the generated column table."""
from pathlib import Path
import pandas as pd
HERE = Path(__file__).resolve().parent
t = pd.read_csv(HERE / "evidence" / "column_classification.csv")
lines = ["| # | Column (exact name) | Meaning | Class | Use | Fill rate |", "|---|---|---|---|---|---|"]
for i, r in t.iterrows():
    lines.append(f"| {i + 1} | `{r.column}` | {r.meaning} | {r['class']} | {r.use} | {r.fill_rate:.3f} |")
body = (HERE / "report_body.md").read_text(encoding="utf-8").replace("{{COLUMN_TABLE}}", "\n".join(lines))
(HERE / "ENDURANCE_GROUND_TRUTH_AUDIT.md").write_text(body, encoding="utf-8")
print("written", len(body), "chars,", len(t), "columns")
