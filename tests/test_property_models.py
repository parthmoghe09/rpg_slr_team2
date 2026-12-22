"""Deflection and endurance endpoints: access control, schema, predictions and SHAP additivity."""

import unittest

from _support import ADMIN, USER, call, client

_, c = client()


def get(kind, path, tok=USER):
    return call(c, "GET", f"/api/property/{kind}/{path}", tok)


def predict(kind, inputs, tok=USER):
    return call(c, "POST", f"/api/property/{kind}/predict", tok, {"inputs": inputs})


class PropertyModels(unittest.TestCase):
    def inputs(self, kind):
        s, schema = get(kind, "schema")
        self.assertEqual(s, 200, schema)
        s, t = get(kind, f"typical?size={schema['sizes'][0]}")
        self.assertEqual(s, 200, t)
        return schema, dict(t["inputs"], _size=t["size"])

    def test_requires_session(self):
        for kind in ("deflection", "endurance"):
            self.assertEqual(get(kind, "schema", None)[0], 401)
            self.assertEqual(predict(kind, {}, None)[0], 401)
        self.assertEqual(get("nothing", "schema")[0], 404)

    def test_deflection(self):
        schema, x = self.inputs("deflection")
        s, r = predict("deflection", x)
        self.assertEqual(s, 200, r)
        self.assertGreater(r["predicted_deflection_mm"], 0)
        total = r["shap"]["base_value"] + sum(k["value"] for k in r["shap"]["contributions"])
        self.assertAlmostEqual(total, r["predicted_deflection_mm"], delta=0.1)
        s, more = predict("deflection", dict(x, **{"Force (kgf)": x["Force (kgf)"] * 1.3}))
        self.assertGreater(more["predicted_deflection_mm"], r["predicted_deflection_mm"])

    def test_endurance(self):
        schema, x = self.inputs("endurance")
        s, r = predict("endurance", x)
        self.assertEqual(s, 200, r)
        for shap, key, tol in (("shap_duration", "predicted_total_duration_h", 0.5),
                               ("shap_final_load", "predicted_final_stage_load_kg", 2)):
            total = r[shap]["base_value"] + sum(k["value"] for k in r[shap]["contributions"])
            self.assertAlmostEqual(total, r[key], delta=tol)
        self.assertEqual(r["derived_result_95h"], "PASS" if r["predicted_total_duration_h"] >= 95 else "FAIL")

    def test_only_essential_inputs_are_mandatory(self):
        for kind in ("deflection", "endurance"):
            schema, x = self.inputs(kind)
            essential = {f["id"]: x[f["id"]] for f in schema["fields"] if f["required"]}
            self.assertEqual(predict(kind, essential)[0], 200)
            for bad in ({}, dict(essential, **{"Pressure (PSI)": -1}), dict(essential, **{"Tyre Type": "Truck"})):
                self.assertEqual(predict(kind, bad)[0], 422)

    def test_project_overview_is_admin_only_and_verified(self):
        self.assertEqual(call(c, "GET", "/api/project/models", USER)[0], 403)
        s, x = self.inputs("endurance")
        before = self.project()["endurance_duration"]["predictionsServed"]
        self.assertEqual(predict("endurance", x)[0], 200)
        models = self.project()
        self.assertEqual(set(models), {"deflection", "endurance_duration", "endurance_final_load"})
        self.assertEqual(models["endurance_duration"]["predictionsServed"], before + 1)
        for m in models.values():
            self.assertEqual(m["artifact"], "verified")
            self.assertEqual([v["status"] for v in m["versions"]].count("live"), 1)

    def project(self):
        s, r = call(c, "GET", "/api/project/models", ADMIN)
        self.assertEqual(s, 200, r)
        return {m["key"]: m for m in r["models"]}

    def test_datasets_cover_all_tasks(self):
        s, data = call(c, "GET", "/api/datasets", ADMIN)
        self.assertEqual(s, 200)
        self.assertEqual({d["task"] for d in data}, {"SLR", "Deflection", "Endurance"})
        self.assertEqual(len(data), 6)
        for d in data:
            self.assertTrue(d["columns"] and d["rows"] and d["status"], d["id"])


if __name__ == "__main__":
    unittest.main()
