from pathlib import Path

import joblib
import mlflow
import mlflow.sklearn
import numpy as np
import pandas as pd

from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from xgboost import XGBRegressor


# ============================================================
# PATHS
# ============================================================

ROOT_DIR = Path(__file__).resolve().parents[1]

DATA_FILE = ROOT_DIR / "tyre_data.csv"
MODEL_DIR = ROOT_DIR / "models"

# MLflow SQLite database
MLFLOW_DB = ROOT_DIR / "mlflow.db"

MODEL_DIR.mkdir(exist_ok=True)


# ============================================================
# CONFIGURATION
# ============================================================

TARGET = "S.L.R (mm)"


# ------------------------------------------------------------
# Numerical features
# ------------------------------------------------------------

NUMERIC_COLUMNS = [
    "OUTER DIA (mm)",
    "SECTION WIDTH (mm)",
    "NSD (mm)",
    "STD. INFLATION PRESSURE (DIM. REPORT) PSI",
    "TREAD WIDTH (mm)",
    "TREAD DEVELOPMENT",
    "SHOULDER DIA (mm)",
    "PLY EPI",
    "QTY PLIES",
    "QTY BREAKERS",
    "RIM WIDTH",
    "RIM HEIGHT",
    "UNLOADED RADIUS (mm)",
    "OD / SW RATIO",
    "SHOULDER DROP",
    "TREAD WIDTH / SW RATIO",
    "PLY REINFORCEMENT INDEX",

    # Test-condition features
    "LOAD %",
    "PRESSURE (PSI)",
    "FORCE (KGF)",
]


# ------------------------------------------------------------
# Categorical features
# ------------------------------------------------------------

CATEGORICAL_COLUMNS = [
    "TYRE SIZE",
    "PLY MATERIAL",
    "RIM CODE",
]


FEATURE_COLUMNS = (
    NUMERIC_COLUMNS
    + CATEGORICAL_COLUMNS
)


# ============================================================
# GROUP COLUMNS
# ============================================================

GROUP_COLUMNS = [
    "TYRE SIZE",
    "OUTER DIA (mm)",
    "SECTION WIDTH (mm)",
    "NSD (mm)",
    "STD. INFLATION PRESSURE (DIM. REPORT) PSI",
    "TREAD WIDTH (mm)",
    "TREAD DEVELOPMENT",
    "SHOULDER DIA (mm)",
    "PLY MATERIAL",
    "PLY EPI",
    "QTY PLIES",
    "QTY BREAKERS",
    "RIM CODE",
    "RIM WIDTH",
    "RIM HEIGHT",
]


# ============================================================
# LOAD DATA
# ============================================================

def load_data():

    print("Loading dataset...")

    df = pd.read_csv(
        DATA_FILE,
        encoding="cp1252"
    )

    print(
        f"Raw dataset shape: {df.shape}"
    )

    return df


# ============================================================
# PREPARE DATA
# ============================================================

def prepare_data(df):

    print("Preparing dataset...")

    # First row contains actual column names
    actual_columns = df.iloc[0].tolist()

    df = df.iloc[1:].copy()

    df.columns = actual_columns

    # Clean column names
    df.columns = (
        df.columns
        .astype(str)
        .str.replace(
            "\n",
            " ",
            regex=False
        )
        .str.replace(
            r"\s+",
            " ",
            regex=True
        )
        .str.strip()
    )

    df.reset_index(
        drop=True,
        inplace=True
    )

    print(
        f"Prepared dataset shape: {df.shape}"
    )

    return df


# ============================================================
# VALIDATE DATA
# ============================================================

def validate_data(df):

    print("Validating data...")

    essential_columns = [
        "TYRE SIZE",
        "OUTER DIA (mm)",
        "SECTION WIDTH (mm)",
        "NSD (mm)",
        "TREAD WIDTH (mm)",
    ]

    # Convert target
    df[TARGET] = pd.to_numeric(
        df[TARGET],
        errors="coerce"
    )

    # Convert essential numerical columns
    for col in [
        "OUTER DIA (mm)",
        "SECTION WIDTH (mm)",
        "NSD (mm)",
        "TREAD WIDTH (mm)",
    ]:

        df[col] = pd.to_numeric(
            df[col],
            errors="coerce"
        )

    # Invalid design rows
    invalid_design = (
        df[essential_columns]
        .isna()
        .any(axis=1)
    )

    # Valid SLR
    valid_slr = (
        df[TARGET].notna()
        & (df[TARGET] > 0)
        & (df[TARGET] < 1200)
    )

    clean_mask = (
        ~invalid_design
        & valid_slr
    )

    clean_df = df.loc[
        clean_mask
    ].copy()

    print(
        f"Original rows : {len(df)}"
    )

    print(
        f"Valid rows    : {len(clean_df)}"
    )

    print(
        f"Removed rows  : "
        f"{len(df) - len(clean_df)}"
    )

    print("SLR range:")

    print(
        f"{clean_df[TARGET].min()} "
        f"to "
        f"{clean_df[TARGET].max()}"
    )

    return clean_df


# ============================================================
# CREATE FEATURES
# ============================================================

def create_features(df):

    print(
        "Creating modelling features..."
    )

    df = df.copy()

    # Numerical columns
    for col in NUMERIC_COLUMNS:

        if col in df.columns:

            df[col] = pd.to_numeric(
                df[col],
                errors="coerce"
            )

    # Categorical columns
    for col in CATEGORICAL_COLUMNS:

        if col in df.columns:

            df[col] = df[col].replace(
                [
                    "nan",
                    "NaN",
                    "None",
                    ""
                ],
                np.nan
            )

    # Check missing feature columns
    missing_features = [
        col
        for col in FEATURE_COLUMNS
        if col not in df.columns
    ]

    if missing_features:

        raise ValueError(
            "Missing required features: "
            f"{missing_features}"
        )

    X = df[
        FEATURE_COLUMNS
    ].copy()

    y = df[
        TARGET
    ].copy()

    return X, y, df


# ============================================================
# CREATE GROUPS
# ============================================================

def create_groups(df):

    group_data = df[
        GROUP_COLUMNS
    ].copy()

    # Replace missing values
    group_data = group_data.fillna(
        "MISSING"
    )

    # Convert everything to string
    group_data = group_data.astype(
        str
    )

    groups = group_data.agg(
        "|".join,
        axis=1
    )

    return groups


# ============================================================
# MAPE
# ============================================================

def calculate_mape(
    y_true,
    y_pred
):

    y_true = np.asarray(
        y_true
    )

    y_pred = np.asarray(
        y_pred
    )

    mask = (
        y_true != 0
    )

    return (
        np.mean(
            np.abs(
                (
                    y_true[mask]
                    - y_pred[mask]
                )
                / y_true[mask]
            )
        )
        * 100
    )


# ============================================================
# MAIN
# ============================================================

def main():

    # ========================================================
    # 1. LOAD
    # ========================================================

    df = load_data()


    # ========================================================
    # 2. PREPARE
    # ========================================================

    df = prepare_data(
        df
    )


    # ========================================================
    # 3. VALIDATE
    # ========================================================

    df = validate_data(
        df
    )


    # ========================================================
    # 4. CREATE FEATURES
    # ========================================================

    X, y, modelling_df = (
        create_features(df)
    )


    # ========================================================
    # 5. CREATE GROUPS
    # ========================================================

    print(
        "Creating groups..."
    )

    groups = create_groups(
        modelling_df
    )

    print(
        f"Unique tyre design groups: "
        f"{groups.nunique()}"
    )


    # ========================================================
    # 6. GROUP-AWARE SPLIT
    # ========================================================

    print(
        "Creating group-aware "
        "train/test split..."
    )

    splitter = GroupShuffleSplit(
        n_splits=1,
        test_size=0.20,
        random_state=42
    )

    train_idx, test_idx = next(
        splitter.split(
            X,
            y,
            groups=groups
        )
    )


    X_train = X.iloc[
        train_idx
    ].copy()

    X_test = X.iloc[
        test_idx
    ].copy()


    y_train = y.iloc[
        train_idx
    ].copy()

    y_test = y.iloc[
        test_idx
    ].copy()


    groups_train = groups.iloc[
        train_idx
    ]

    groups_test = groups.iloc[
        test_idx
    ]


    print(
        f"Training rows: "
        f"{len(X_train)}"
    )

    print(
        f"Testing rows : "
        f"{len(X_test)}"
    )

    print(
        f"Training groups: "
        f"{groups_train.nunique()}"
    )

    print(
        f"Testing groups : "
        f"{groups_test.nunique()}"
    )


    # ========================================================
    # 7. CHECK GROUP LEAKAGE
    # ========================================================

    overlap = set(
        groups_train
    ).intersection(
        set(groups_test)
    )

    print(
        f"Group overlap: "
        f"{len(overlap)}"
    )

    if len(overlap) != 0:

        raise RuntimeError(
            "Group leakage detected!"
        )


    # ========================================================
    # 8. PREPROCESSING
    # ========================================================

    print(
        "Building preprocessing pipeline..."
    )


    numeric_pipeline = Pipeline(
        steps=[
            (
                "imputer",
                SimpleImputer(
                    strategy="median"
                )
            )
        ]
    )


    categorical_pipeline = Pipeline(
        steps=[
            (
                "imputer",
                SimpleImputer(
                    strategy="most_frequent"
                )
            ),
            (
                "onehot",
                OneHotEncoder(
                    handle_unknown="ignore",
                    sparse_output=True
                )
            )
        ]
    )


    preprocessor = ColumnTransformer(
        transformers=[
            (
                "numeric",
                numeric_pipeline,
                NUMERIC_COLUMNS
            ),
            (
                "categorical",
                categorical_pipeline,
                CATEGORICAL_COLUMNS
            )
        ]
    )


    # ========================================================
    # 9. XGBOOST
    # ========================================================

    print(
        "Building XGBoost model..."
    )


    model = XGBRegressor(

        objective="reg:squarederror",

        n_estimators=500,

        max_depth=6,

        learning_rate=0.05,

        subsample=0.8,

        colsample_bytree=0.8,

        random_state=42,

        n_jobs=-1
    )


    # ========================================================
    # 10. COMPLETE PIPELINE
    # ========================================================

    pipeline = Pipeline(
        steps=[
            (
                "preprocessor",
                preprocessor
            ),
            (
                "model",
                model
            )
        ]
    )


    # ========================================================
    # 11. MLFLOW
    # ========================================================

    print(
        "Starting MLflow..."
    )

    # IMPORTANT:
    # MLflow 3.x no longer allows the old
    # filesystem tracking backend by default.
    #
    # We therefore use SQLite.

    tracking_uri = (
        f"sqlite:///{MLFLOW_DB}"
    )

    mlflow.set_tracking_uri(
        tracking_uri
    )

    mlflow.set_experiment(
        "SLR-Prediction"
    )


    # ========================================================
    # 12. TRAIN
    # ========================================================

    print(
        "Training model..."
    )

    with mlflow.start_run():

        pipeline.fit(
            X_train,
            y_train
        )


        # ====================================================
        # 13. PREDICTION
        # ====================================================

        print(
            "Generating predictions..."
        )

        y_pred = pipeline.predict(
            X_test
        )


        # ====================================================
        # 14. METRICS
        # ====================================================

        mape_value = calculate_mape(
            y_test,
            y_pred
        )

        mae_value = mean_absolute_error(
            y_test,
            y_pred
        )

        rmse_value = np.sqrt(
            mean_squared_error(
                y_test,
                y_pred
            )
        )

        r2_value = r2_score(
            y_test,
            y_pred
        )


        # ====================================================
        # 15. RESULTS
        # ====================================================

        print()

        print(
            "=" * 60
        )

        print(
            "MODEL RESULTS"
        )

        print(
            "=" * 60
        )

        print(
            f"MAPE : "
            f"{mape_value:.4f}%"
        )

        print(
            f"MAE  : "
            f"{mae_value:.4f}"
        )

        print(
            f"RMSE : "
            f"{rmse_value:.4f}"
        )

        print(
            f"R2   : "
            f"{r2_value:.4f}"
        )

        print(
            "=" * 60
        )


        # ====================================================
        # 16. LOG PARAMETERS
        # ====================================================

        mlflow.log_params(
            {

                "model":
                    "XGBRegressor",

                "n_estimators":
                    500,

                "max_depth":
                    6,

                "learning_rate":
                    0.05,

                "subsample":
                    0.8,

                "colsample_bytree":
                    0.8,

                "random_state":
                    42,

                "test_size":
                    0.20,

                "split_type":
                    "GroupShuffleSplit",

                "num_features":
                    len(
                        NUMERIC_COLUMNS
                    ),

                "categorical_features":
                    len(
                        CATEGORICAL_COLUMNS
                    )
            }
        )


        # ====================================================
        # 17. LOG METRICS
        # ====================================================

        mlflow.log_metrics(
            {

                "MAPE":
                    float(
                        mape_value
                    ),

                "MAE":
                    float(
                        mae_value
                    ),

                "RMSE":
                    float(
                        rmse_value
                    ),

                "R2":
                    float(
                        r2_value
                    )
            }
        )


        # ====================================================
        # 18. SAVE MODEL
        # ====================================================

        model_path = (
            MODEL_DIR
            / "slr_model.pkl"
        )

        joblib.dump(
            pipeline,
            model_path
        )

        print()

        print(
            "Model saved to:"
        )

        print(
            model_path
        )


        # ====================================================
        # 19. LOG MODEL
        # ====================================================

        print(
            "Logging model to MLflow..."
        )

        mlflow.sklearn.log_model(
            pipeline,
            name="slr_model"
        )

        print(
            "MLflow run completed."
        )


    # ========================================================
    # 20. FINAL STATUS
    # ========================================================

    print()

    print(
        "=" * 60
    )

    print(
        "TRAINING COMPLETED SUCCESSFULLY"
    )

    print(
        "=" * 60
    )

    print(
        f"Final MAPE: "
        f"{mape_value:.4f}%"
    )

    print(
        f"Model: "
        f"{model_path}"
    )

    print(
        f"MLflow DB: "
        f"{MLFLOW_DB}"
    )

    print(
        "=" * 60
    )


# ============================================================
# ENTRY POINT
# ============================================================

if __name__ == "__main__":
    main()