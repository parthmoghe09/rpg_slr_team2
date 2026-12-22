import pandas as pd
import numpy as np

INPUT_FILE = "data/processed/slr_cleaned.csv"
OUTPUT_FILE = "data/processed/slr_feature_engineered.csv"

df = pd.read_csv(INPUT_FILE)

print("Dataset loaded successfully.")
print("Shape:", df.shape)
print("\nColumns:")
print(df.columns.tolist())

numeric_columns = [
    "outer_dia_(mm)",
    "section_width_(mm)",
    "nsd_(mm)",
    "std._inflation_pressure_(dim._report)_psi",
    "deflection_test_pressure_psi",
    "tread_width_(mm)",
    "tread_development",
    "shoulder_dia_(mm)",
    "ply_epi",
    "qty_plies",
    "qty_breakers",
    "rim_width",
    "rim_height",
    "load_percent",
    "pressure_psi",
    "force_kgf",
    "slr_mm"
]

for col in numeric_columns:
    df[col] = pd.to_numeric(df[col], errors="coerce")

print(df[numeric_columns].dtypes)