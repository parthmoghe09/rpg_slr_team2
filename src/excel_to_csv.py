import pandas as pd
import os


INPUT_FILE = "data/raw/CEAT_Tyre_Data.xlsx"
OUTPUT_FILE = "data/intermediate/CEAT_Tyre_Data_raw.csv"


if not os.path.exists(INPUT_FILE):
    raise FileNotFoundError(
        f"Excel file not found: {INPUT_FILE}"
    )


excel_file = pd.ExcelFile(INPUT_FILE)

print("Available sheets:")
print(excel_file.sheet_names)



SHEET_NAME = excel_file.sheet_names[0]


df = pd.read_excel(
    INPUT_FILE,
    sheet_name=SHEET_NAME,
    header=1
)


print("\nDataset loaded successfully.")

print("Rows:", len(df))
print("Columns:", len(df.columns))

print("\nActual column names:")
print(df.columns.tolist())

print("\nFirst 5 rows:")
print(df.head())



os.makedirs(
    "data/intermediate",
    exist_ok=True
)


df.to_csv(
    OUTPUT_FILE,
    index=False
)


print("\nExcel successfully converted to CSV.")
print("Saved at:", OUTPUT_FILE)