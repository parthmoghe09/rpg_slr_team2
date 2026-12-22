import pandas as pd
import numpy as np
import os



INPUT_FILE = "data/intermediate/CEAT_Tyre_Data_raw.csv"

OUTPUT_FILE = "data/processed/CEAT_Tyre_Data_cleaned.csv"



df = pd.read_csv(INPUT_FILE)

print("Dataset loaded successfully.")

print("\nOriginal shape:")
print(df.shape)

print("\nColumn names:")
print(df.columns.tolist())

empty_rows = df.isna().all(axis=1)

print(
    "\nCompletely empty rows:",
    empty_rows.sum()
)

empty_columns = df.isna().all(axis=0)

print(
    "\nCompletely empty columns:"
)

print(
    df.columns[empty_columns].tolist()
)

df.columns = (
    df.columns
    .str.strip()
    .str.lower()
    .str.replace(" ", "_")
)

print("\nCleaned column names:")
print(df.columns.tolist())

text_columns = df.select_dtypes(
    include="object"
).columns

for column in text_columns:
    df[column] = df[column].str.strip()

duplicate_count = df.duplicated().sum()

print(
    "\nDuplicate rows:",
    duplicate_count
)

missing_report = pd.DataFrame({
    "missing_count": df.isna().sum(),
    "missing_percentage": df.isna().mean() * 100
})

missing_report = missing_report.sort_values(
    "missing_percentage",
    ascending=False
)

print("\nMissing Value Report:")
print(missing_report)


df.columns = (
    df.columns
    .str.strip()
    .str.replace("\n", "_", regex=False)
    .str.replace(" ", "_", regex=False)
)

print("\nCleaned column names:")
print(df.columns.tolist())

df = df.rename(columns={
    "defl._test_pressures_(psi)": "deflection_test_pressure_psi",
    "load_%": "load_percent",
    "pressure_(psi)": "pressure_psi",
    "force_(kgf)": "force_kgf",
    "s.l.r_(mm)": "slr_mm"
})

print("\nColumn names after renaming:")
print(df.columns.tolist())



target_column = "slr_mm"

excluded_columns = [
    "load_percent",
    "pressure_psi",
    "force_kgf",
    "deflection",
    "deflection_test_pressure_psi",
    "match",
    "radial_stiffness"
]

print("\n========== LEAKAGE CHECK ==========")

print("\nTarget variable:")
print(target_column)

print("\nPotential leakage / test variables present:")

for column in excluded_columns:

    if column in df.columns:
        print("FOUND:", column)
    else:
        print("NOT FOUND:", column)

# ============================================
# DROP UNNECESSARY COLUMN
# ============================================

df = df.drop(columns=["match"])

print("\nDropped 'match' column.")
print("Current shape:", df.shape)

# ============================================
# REMOVE DUPLICATE ROWS
# ============================================

duplicate_count = df.duplicated().sum()

print("\nDuplicate rows before removal:", duplicate_count)

df = df.drop_duplicates()

print("Duplicate rows after removal:", df.duplicated().sum())
print("Shape after removing duplicates:", df.shape)


# ============================================
# REMOVE ROWS WITH ANY MISSING VALUES
# ============================================

missing_rows = df.isna().any(axis=1).sum()

print("\nRows with at least one missing value:", missing_rows)

df = df.dropna()

print("Rows remaining after removing incomplete rows:", len(df))
print("Shape after removing incomplete rows:", df.shape)

# ============================================
# VERIFY MISSING VALUES
# ============================================

print("\nMissing values after cleaning:")

print(df.isna().sum().sort_values(ascending=False))
print("\nTotal missing values:", df.isna().sum().sum())

# ============================================
# FINAL DATASET CHECK
# ============================================

print("\n========== FINAL CLEANED DATASET ==========")
print("Rows:", df.shape[0])
print("Columns:", df.shape[1])

print("\nColumns:")
print(df.columns.tolist())

# ============================================
# SAVE CLEANED DATASET
# ============================================

OUTPUT_FILE = "data/processed/slr_cleaned.csv"

df.to_csv(OUTPUT_FILE, index=False)

print(f"\nCleaned dataset saved to: {OUTPUT_FILE}")

# ============================================
# VERIFY SAVED CSV
# ============================================

df_check = pd.read_csv(OUTPUT_FILE)

print("\nSaved CSV loaded successfully.")
print("Shape:", df_check.shape)

print("\nMissing values:")
print(df_check.isna().sum().sum())

print("\nColumns:")
print(df_check.columns.tolist())


print("\n========================================")
print("          DATA CLEANING SUMMARY")
print("========================================")

print("Original rows:              5186")
print("Duplicate rows removed:     364")
print("Rows with missing values:   ", missing_rows)
print("Final rows:                 ", len(df))
print("Final columns:              ", len(df.columns))
print("Missing values remaining:   ", df.isna().sum().sum())
print("========================================")