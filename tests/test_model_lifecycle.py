"""Production model: startup load, validation, switching, failure modes, concurrency, prediction regression."""

import json
import threading
import time
import unittest

import numpy as np
import pandas as pd

from _support import ADMIN, MASTER, TMP, USER, call, client

m, c = client()
V2, RF = m.V2_MODEL_ID, m.TUNED_RF_MODEL_ID

# Established baselines (served v2 bundle; Tuned RF values from reports/v2/private/api_snapshot_before.json).
V2_BASELINE = {0: 298.51, 405: 740.33, 1000: 943.72, 3000: 892.92}
DF = pd.read_csv(m.CLEANED_CSV_PATH)


def record(i):
    r = DF.iloc[i].to_dict()
    r.pop("force_kgf", None)
    return {k: (float(v) if isinstance(v, (int, float, np.number)) and not pd.isna(v) else str(v)) for k, v in r.items()}


def predict(rec, tok=USER):
    return call(c, "POST", "/api/predict", tok, {"inputs": rec})


def select(model_id, tok=ADMIN):
    return call(c, "POST", "/api/models/select", tok, {"model_id": model_id})


class Startup(unittest.TestCase):
    def test_default_model_loaded_and_ready(self):
        self.assertEqual(m.selected_model_id, V2)
        self.assertIsNone(m.model_error)
        self.assertEqual(c.get("/api/ready").status_code, 200)
        self.assertEqual(c.get("/api/health").json(), {"status": "ok", "model_loaded": True})


class DomainIntegrity(unittest.TestCase):
    def test_registry_artifact_and_feature_policy(self):
        entry = m.registry_entry(V2)
        self.assertEqual(m.v2_predictor.input_columns, entry["featureIds"])  # same order as trained
        forbidden = {"force_kgf", "deflection", "deflection_test_pressure_psi", "slr_mm", "match", "tyre", "radial_stiffness"}
        self.assertFalse(forbidden & set(entry["featureIds"]))
        meta = json.load(open(m.os.path.join(m.os.path.dirname(m.V2_BUNDLE_PATH), "metadata.json")))
        self.assertEqual(meta["input_columns"], entry["featureIds"])
        self.assertEqual(meta["selection"]["target"], "T2")
        self.assertIn("(R0-SLR)/H", entry["targetTransform"])

    def test_known_predictions_and_shap_additivity(self):
        select(V2)
        for i, expected in V2_BASELINE.items():
            with self.subTest(row=i):
                s, b = predict(record(i))
                self.assertEqual(s, 200)
                self.assertEqual(b["model_name"], "ExtraTrees SLR v2")
                self.assertAlmostEqual(b["predicted_slr_mm"], expected, places=2)
                total = b["shap"]["base_value_mm"] + sum(x["value"] for x in b["shap"]["contributions"])
                self.assertAlmostEqual(total, b["predicted_slr_mm"], delta=0.02)  # inverse-T2 SHAP adds up in mm

    def test_rf_regression_against_snapshot(self):
        snap = json.load(open("reports/v2/private/api_snapshot_before.json"))
        self.assertEqual(select(RF)[0], 200)
        try:
            for s in snap:
                self.assertAlmostEqual(predict(s["inputs"])[1]["predicted_slr_mm"], s["pred"], places=6)
        finally:
            select(V2)

    def test_what_if(self):
        base = record(0)
        for pct in (-15, 0, 15):
            sim = dict(base, load_percent=round(base["load_percent"] * (1 + pct / 100), 2))
            s, b = call(c, "POST", "/api/what-if", USER, {"baseline_inputs": base, "simulated_inputs": sim})
            with self.subTest(pct=pct):
                self.assertEqual(s, 200)
                self.assertAlmostEqual(b["baseline_slr_mm"], V2_BASELINE[0], places=2)
                self.assertAlmostEqual(b["delta_slr_mm"], b["simulated_slr_mm"] - b["baseline_slr_mm"], places=2)
                if pct == 0:
                    self.assertEqual(b["delta_slr_mm"], 0)
        self.assertEqual(call(c, "POST", "/api/what-if", USER, {"baseline_inputs": base})[0], 422)


class InputValidation(unittest.TestCase):
    def test_invalid_inputs_never_produce_a_radius(self):
        base = record(0)
        cases = {
            "empty": {},
            "text in numeric": dict(base, **{"outer_dia_(mm)": "abc"}),
            "negative diameter": dict(base, **{"outer_dia_(mm)": -626}),
            "zero pressure": dict(base, pressure_psi=0),
            "negative breakers": dict(base, qty_breakers=-1),
            "missing tyre size": {k: v for k, v in base.items() if k != "tyre_size"},
            "boolean": dict(base, load_percent=True),
        }
        for label, inputs in cases.items():
            with self.subTest(label):
                s, d = predict(inputs)
                self.assertEqual(s, 422, d)
                self.assertNotIn("predicted_slr_mm", d)
        s, _ = call(c, "POST", "/api/what-if", USER, {"baseline_inputs": base, "simulated_inputs": cases["negative diameter"]})
        self.assertEqual(s, 422)

    def test_extrapolation_and_unseen_sizes_still_allowed(self):
        base = record(0)
        self.assertEqual(predict(dict(base, **{"outer_dia_(mm)": 3000}))[0], 200)  # beyond training max (UI warns)
        self.assertEqual(predict(dict(base, tyre_size="999/99R99"))[0], 200)   # v2 parses size strings
        extra = dict(base, force_kgf=999, slr_mm=1, deflection_test_pressure_psi=5)
        self.assertAlmostEqual(predict(extra)[1]["predicted_slr_mm"], V2_BASELINE[0], places=2)  # leakage fields ignored


class Switching(unittest.TestCase):
    def tearDown(self):
        m.ARTIFACT_PATHS[V2] = m.V2_BUNDLE_PATH
        m.ARTIFACT_PATHS[RF] = m.TUNED_RF_PATH
        select(V2)

    def test_switch_takes_effect_without_restart_and_is_persisted(self):
        self.assertEqual(select(RF)[0], 200)
        self.assertEqual(predict(record(0))[1]["model_name"], "Tuned Random Forest")
        self.assertEqual(m.app_store.get_setting("active_model_id"), RF)
        self.assertEqual(select(V2)[0], 200)
        self.assertEqual(m.app_store.get_setting("active_model_id"), V2)

    def _refused(self, reason_fragment):
        s, d = select(V2)
        self.assertEqual(s, 409, d)
        self.assertIn(reason_fragment, d["detail"])
        self.assertNotIn(":\\", d["detail"])  # no server paths
        self.assertEqual(m.selected_model_id, RF)
        self.assertEqual(predict(record(0))[1]["model_name"], "Tuned Random Forest")

    def _drop_v2_cache(self):
        self.cached = m.v2_predictor
        m.v2_predictor = None

    def _restore_v2_cache(self):
        m.v2_predictor = self.cached

    def test_invalid_switches_keep_previous_model(self):
        select(RF)
        self._drop_v2_cache()
        try:
            bad = TMP / "corrupt.pkl"
            bad.write_bytes(b"not a model")
            m.ARTIFACT_PATHS[V2] = str(bad)
            self._refused("checksum")
            m.ARTIFACT_PATHS[V2] = str(TMP / "missing.pkl")
            self._refused("not found")
            m.ARTIFACT_PATHS[V2] = m.V2_BUNDLE_PATH
            # incompatible feature list in the registry
            real = m.registry_entry
            m.registry_entry = lambda mid: dict(real(mid), featureIds=real(mid)["featureIds"][:-1]) if mid == V2 else real(mid)
            try:
                self._refused("featureIds")
            finally:
                m.registry_entry = real
            # incompatible dependencies / unpicklable artifact
            real_load = m.joblib.load
            m.joblib.load = lambda *a, **k: (_ for _ in ()).throw(ModuleNotFoundError("lightgbm"))
            try:
                self._refused("incompatible or corrupt")
            finally:
                m.joblib.load = real_load
            # invalid model output
            real_v2 = m._load_v2
            class Bad:
                input_columns = real(V2)["featureIds"]
                def explain_record(self, rec):
                    return {"predicted_slr_mm": float("nan")}
            m._load_v2 = lambda entry, data: Bad()
            try:
                self._refused("not a valid radius")
            finally:
                m._load_v2 = real_v2
        finally:
            self._restore_v2_cache()

    def test_unknown_and_unservable(self):
        self.assertEqual(select("model-xgb-cond")[0], 400)
        self.assertEqual(select("bogus")[0], 400)
        self.assertEqual(call(c, "POST", "/api/models/select", ADMIN, {})[0], 400)

    def test_load_uses_the_verified_bytes(self):
        # The loader receives the bytes that were hashed; changing the file afterwards cannot affect it.
        entry, data = m._check_artifact(V2)
        self.assertEqual(m.hashlib.sha256(data).hexdigest(), entry["artifactSha256"])
        self.assertEqual(m._load_v2(entry, data).input_columns, entry["featureIds"])

    def test_concurrent_predictions_and_switches(self):
        results, errors = [], []

        def worker():
            try:
                s, b = predict(record(0))
                results.append((s, b["model_name"], b["predicted_slr_mm"]))
            except Exception as e:  # pragma: no cover
                errors.append(repr(e))

        ths = [threading.Thread(target=worker) for _ in range(16)]
        switches = [threading.Thread(target=lambda mid=mid: select(mid)) for mid in (RF, V2, RF, V2)]
        for i, t in enumerate(ths):
            t.start()
            if i % 4 == 0:
                switches[i // 4].start()
        [t.join() for t in ths + switches]
        self.assertFalse(errors)
        ok = {("ExtraTrees SLR v2", 298.51), ("Tuned Random Forest", 363.89)}
        self.assertTrue(all(s == 200 and (n, v) in ok for s, n, v in results), results)
        self.assertEqual(m.app_store.get_setting("active_model_id"), m.selected_model_id)


class FailedStartup(unittest.TestCase):
    def test_broken_persisted_model_fails_closed(self):
        cached = m.v2_predictor
        bad = TMP / "corrupt2.pkl"
        bad.write_bytes(b"broken")
        m.ARTIFACT_PATHS[V2] = str(bad)
        m.v2_predictor = None
        try:
            m.startup_load_model()  # same code path as process start
            s, d = predict(record(0))
            self.assertEqual(s, 503)
            self.assertIn("failed to load", d["detail"])
            self.assertEqual(c.get("/api/ready").status_code, 503)
            self.assertEqual(c.get("/api/health").json()["status"], "degraded")
            self.assertEqual(m.selected_model_id, V2)  # no silent substitution
        finally:
            m.ARTIFACT_PATHS[V2] = m.V2_BUNDLE_PATH
            m.v2_predictor = cached
            m.startup_load_model()
        self.assertEqual(predict(record(0))[0], 200)


class Performance(unittest.TestCase):
    def test_latency(self):
        t = time.time()
        for _ in range(5):
            predict(record(0))
        per = (time.time() - t) / 5
        print(f"\n    mean /api/predict latency (v2, in-process): {per:.2f}s")
        self.assertLess(per, 5)


if __name__ == "__main__":
    unittest.main(verbosity=2)
