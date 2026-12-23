# CEAT tyre prediction

Predicts three things about an agricultural tyre from its design and test conditions.

| Model | Predicts | Result on tyre sizes it never saw |
|---|---|---|
| SLR | Static loaded radius (mm) | MAPE 2.15%, MAE 12.3 mm, R² 0.986 |
| Deflection | Deflection under load (mm) | MAPE 5.6%, MAE 5.06 mm, R² 0.976 |
| Endurance | Total test duration (h) | MAE 17.1 h, R² 0.38 (modest) |
| Endurance | Final stage load (kg) | MAE 322 kg, R² 0.984 (close to a rated-load rule) |

The web app has a pane for each: SLR, Deflection and Endurance (hours and final load). Deflection and Endurance also run from the command line.

## Where everything is

| Folder | Contents |
|---|---|
| `ui/` | Web app (Next.js): sign-in, prediction, what-if, admin screens |
| `src/api/` | Prediction service (FastAPI), accounts and permissions |
| `src/slr_v2/`, `src/*.py` | SLR features, inference and data preparation |
| `training/slr/` | SLR experiments, run in number order (`00_` to `12_`) |
| `training/deflection/` | `d1` audit, `d2` model comparison, `d3` final model; `predict.py` |
| `training/endurance/` | `train.py`, `predictor.py` |
| `notebooks/` | SLR exploration and first modelling round |
| `models/` | Saved models: SLR (`v2_candidates/` is served), `deflection/`, `endurance/` |
| `data/` | Input data (from `ceat-assets.zip`, see [data/README.md](data/README.md)) |
| `reports/` | Results: `v2/` (SLR), `deflection/`, `endurance/` |
| `tests/` | Service tests |
| `docs/` | Project documents, architecture diagrams, sign-in guide |
| `archive/` | Earlier experiments, kept for history. Superseded and not expected to run |

## Start here

- SLR: [reports/v2/SLR_v2_report.md](reports/v2/SLR_v2_report.md)
- Deflection: [reports/deflection/03_final/final_report.md](reports/deflection/03_final/final_report.md)
- Endurance: [reports/endurance/README.md](reports/endurance/README.md) and the [data audit](reports/endurance/data_audit/ENDURANCE_GROUND_TRUTH_AUDIT.md)

## Setup

You need:

- Python 3.10 (tested), Node.js 20 or newer, Git
- `ceat-assets.zip` from the project owner. It holds CEAT's data and the trained models, which are confidential and not stored on GitHub

```bash
git clone https://github.com/parthmoghe09/rpg_slr_team2.git
cd rpg_slr_team2
# put ceat-assets.zip in this folder
python setup_project.py
python run.py
```

Then open http://localhost:3000. Setup takes several minutes: it unpacks and checksum-verifies the data and models, creates `.venv`, installs the Python and web packages and writes `ui/.env.local` with a new session secret.

`python run.py` starts the app in development mode, where the demo accounts (`ui/lib/auth/demo-accounts.ts`) are on. They are for demonstration only.

Stop any other copy of the app first: the web app reuses whatever prediction service already answers on port 8000.

| Command | What it does |
|---|---|
| `python run.py` | Web app on :3000, prediction service on :8000 |
| `python run.py prod` | Production build and start; demo sign-in is off, see [DEPLOYMENT.md](DEPLOYMENT.md) |
| `python run.py test` | Service tests |
| `python run.py predict deflection input.csv out.csv` | Deflection predictions for a CSV |
| `python run.py predict endurance input.csv out.csv` | Endurance predictions for a CSV |
| `python run.py train endurance` | Retrain both endurance models and publish them to the app |
| `python run.py train deflection` | Retrain the deflection model (about an hour) and publish it |

Retraining overwrites the served model files, `training/endurance/README.md` and `models/project_catalog.json` metrics. Restart the app afterwards. The SLR model is final; its experiments are in `training/slr/`.

The notebooks and the legacy trial script need more packages: `python setup_project.py --extras`. Notebooks are stored without their outputs.

### For the project owner

After data or models change, rebuild the shared zip, commit the updated `assets.manifest.json`, and send the zip privately:

```bash
python scripts/make_assets.py      # writes ceat-assets.zip (ignored by git)
```

## Known limits

- Endurance duration depends on the planned test schedule, which is not recorded. A predicted 80–95 h is uncertain, not a fail.
- SLR misses the 1.5% MAPE goal, mainly because some sizes were tested with different reference loads.
- Deflection is less accurate on Bias tyres (15 sizes only) and above 150% load.
