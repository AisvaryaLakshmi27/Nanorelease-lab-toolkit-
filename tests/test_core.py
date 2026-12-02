import math
import random
import unittest

from nanorelease import analysis, demo
from nanorelease.doseresponse import logistic4
from nanorelease.errors import ValidationError
from nanorelease.kinetics import MODEL_BY_NAME, aicc
from nanorelease.optimize import nelder_mead
from nanorelease.series import load_series, parse_csv
from nanorelease.simulate import k_release, release_pct_closed_form


def synth(fn, times, sd, seed=0):
    r = random.Random(seed)
    return {"x": times, "replicates": [[fn(t) + r.gauss(0, sd) for _ in range(3)] for t in times]}


TIMES = [0.5, 1, 2, 4, 8, 12, 24, 48, 72]


class OptimizerTests(unittest.TestCase):
    def test_minimises_rosenbrock(self):
        f = lambda p: (1 - p[0]) ** 2 + 100 * (p[1] - p[0] ** 2) ** 2
        x, v = nelder_mead(f, [-1.2, 1.0], step=0.5)
        self.assertLess(v, 1e-8)
        self.assertAlmostEqual(x[0], 1.0, places=3)


class ParsingTests(unittest.TestCase):
    def test_csv_with_header_comments_and_blanks(self):
        xs, reps = parse_csv("# c\ntime,a,b\n0,0,0\n1, 5.5 ,6,\n")
        self.assertEqual(xs, [0.0, 1.0])
        self.assertEqual(reps[1], [5.5, 6.0])

    def test_rejects_bad_input(self):
        for bad in ("", "1,abc\n", "time,a\n1,2\nx,3\n", "1\n"):
            with self.assertRaises(ValidationError):
                parse_csv(bad)
        with self.assertRaises(ValidationError):
            load_series({"csv": "1,5\n2,6\n"}, min_points=4)
        with self.assertRaises(ValidationError):
            load_series({"x": [1, 2], "replicates": [[1]]}, 1)

    def test_replicates_merge_and_sort(self):
        s = load_series({"csv": "2,10\n1,4\n1,6\n"}, 2)
        self.assertEqual(s.x, [1.0, 2.0])
        self.assertEqual((s.mean[0], s.n[0]), (5.0, 2))


class ReleaseFitTests(unittest.TestCase):
    def fit(self, fn, sd=0.4):
        return analysis.run("release_fit", synth(fn, TIMES, sd))["result"]

    def test_zero_order_wins_for_linear_release(self):
        r = self.fit(lambda t: 1.2 * t)
        self.assertEqual(r["best"], "zero_order")
        self.assertAlmostEqual(r["models"][0]["params"]["k"], 1.2, delta=0.05)

    def test_first_order_parameters_recovered(self):
        r = self.fit(lambda t: 40 * (1 - math.exp(-0.15 * t)))
        m = {x["name"]: x for x in r["models"]}["first_order"]
        self.assertAlmostEqual(m["params"]["Fmax"], 40, delta=2)
        self.assertAlmostEqual(m["params"]["k"], 0.15, delta=0.03)
        self.assertIn(r["best"], {"first_order", "weibull"})

    def test_weibull_demo_is_recovered_with_overwhelming_weight(self):
        r = analysis.run("release_fit", {"csv": demo.DATASETS["release_ph55"]()})["result"]
        self.assertEqual(r["best"], "weibull")
        self.assertGreater(r["models"][0]["weight"], 0.95)
        p = r["models"][0]["params"]
        self.assertAlmostEqual(p["Fmax"], 92, delta=3)
        self.assertAlmostEqual(p["td"], 9, delta=1.5)
        self.assertAlmostEqual(p["b"], 1.35, delta=0.2)

    def test_korsmeyer_exponent_recovers_fickian_regime(self):
        r = self.fit(lambda t: 12 * t ** 0.40, sd=0.2)
        kp = {x["name"]: x for x in r["models"]}["korsmeyer_peppas"]
        self.assertAlmostEqual(kp["params"]["n"], 0.40, delta=0.05)
        self.assertEqual(r["interpretation"]["mechanism"]["regime"], "Fickian diffusion")

    def test_weights_sum_to_one_and_ranking_is_sorted(self):
        r = self.fit(lambda t: 30 * (1 - math.exp(-0.1 * t)))
        self.assertAlmostEqual(sum(m["weight"] for m in r["models"]), 1.0, places=4)
        a = [m["aicc"] for m in r["models"]]
        self.assertEqual(a, sorted(a))

    def test_too_few_points_degrade_gracefully(self):
        r = analysis.run("release_fit", {"x": [1, 2, 4, 8], "replicates": [[5], [9], [15], [24]]})["result"]
        self.assertIsNone({m["name"]: m for m in r["models"]}["weibull"]["aicc"])  # 4 pts, 3 params: no AICc
        self.assertIsNotNone(r["best"])

    def test_aicc_penalises_parameters(self):
        self.assertGreater(aicc(10, 12, 3), aicc(10, 12, 1))
        self.assertIsNone(aicc(1, 3, 2))


class DoseResponseTests(unittest.TestCase):
    CONC = [0.01, 0.03, 0.1, 0.3, 1, 3, 10, 30, 100]

    def data(self, ic50, hill, sd=1.5, seed=3):
        r = random.Random(seed)
        return {"x": self.CONC, "replicates": [[logistic4(math.log10(c), 5, 100, math.log10(ic50), hill) + r.gauss(0, sd)
                                                 for _ in range(3)] for c in self.CONC], "n_boot": 120}

    def test_recovers_ic50_across_many_noisy_experiments(self):
        # 15 independent synthetic experiments: the point estimate must stay within 10% of the truth.
        for seed in range(15):
            d = self.data(2.5, 1.4, seed=seed); d["n_boot"] = 0
            out = analysis.run("dose_response", d)["result"]
            self.assertAlmostEqual(out["ic50"], 2.5, delta=0.25, msg=f"seed {seed}")
            self.assertGreater(out["r2"], 0.98)

    def test_bootstrap_interval_is_well_formed(self):
        out = analysis.run("dose_response", self.data(2.5, 1.4))["result"]
        lo, hi = out["ic50_ci95_bootstrap"]
        self.assertLess(lo, out["ic50"]); self.assertGreater(hi, out["ic50"]); self.assertLess(hi / lo, 1.5)

    def test_compare_arms_nano_improves_selectivity(self):
        arms = {n.replace("dose_", ""): {"csv": demo.DATASETS[n]()} for n in
                ("dose_free_target", "dose_nano_target", "dose_free_normal", "dose_nano_normal")}
        c = analysis.run("formulation_compare", {"arms": arms, "n_boot": 20})["result"]["comparison"]
        self.assertAlmostEqual(c["potency_fold_improvement"], 8.0 / 1.5, delta=1.2)
        self.assertGreater(c["selectivity_gain"], 5)
        self.assertGreater(c["selectivity_index"]["nano"], c["selectivity_index"]["free"])

    def test_compare_requires_two_valid_arms(self):
        with self.assertRaises(ValidationError):
            analysis.run("formulation_compare", {"arms": {"free_target": {"csv": "1,2\n"}}})
        with self.assertRaises(ValidationError):
            analysis.run("formulation_compare", {"arms": {"bogus": {}, "free_target": {}}})


class SimulationTests(unittest.TestCase):
    def test_rk4_matches_closed_form_and_conserves_mass(self):
        inp = {"ph_values": [7.4, 5.5], "ph50": 6.2, "steepness": 2.0, "k_min": 0.005, "k_max": 0.3, "burst_pct": 5}
        out = analysis.run("simulate_release", inp)["result"]
        self.assertLess(out["mass_balance_max_error"], 1e-9)
        for c in out["curves"]:
            k = k_release(c["ph"], 0.005, 0.3, 6.2, 2.0)
            at24 = dict((t, v) for t, v in c["release_curve"])[24.0]
            self.assertAlmostEqual(at24, release_pct_closed_form(k, 24, 5), delta=1e-4)

    def test_acid_trigger_gives_selectivity_and_monotone_release(self):
        out = analysis.run("simulate_release", {"ph50": 6.2})["result"]
        self.assertGreater(out["selectivity"]["ratio"], 3)
        for c in out["curves"]:
            vals = [v for _, v in c["release_curve"]]
            self.assertEqual(vals, sorted(vals))

    def test_input_validation(self):
        for bad in ({"ph_values": []}, {"k_min": 1, "k_max": 0.1}, {"hours": 0}, {"burst_pct": "x"}):
            with self.assertRaises(ValidationError):
                analysis.run("simulate_release", bad)

    def test_design_space_results_satisfy_the_spec(self):
        r = analysis.run("design_space", {"min_release_pct": 70, "max_leak_pct": 8})["result"]
        self.assertGreater(r["feasible"], 0)
        for d in r["top_designs"]:
            self.assertGreaterEqual(d["release_target_pct"], 70)
            self.assertLessEqual(d["leak_blood_pct"], 8)
        sel = [d["selectivity"] for d in r["top_designs"]]
        self.assertEqual(sel, sorted(sel, reverse=True))

    def test_impossible_spec_reports_nothing_feasible(self):
        r = analysis.run("design_space", {"min_release_pct": 100, "max_leak_pct": 0, "burst_pct": 10})["result"]
        self.assertEqual(r["feasible"], 0)


class FormulationTests(unittest.TestCase):
    def test_encapsulation_metrics(self):
        r = analysis.run("encapsulation", {"total_drug_mg": 10, "free_drug_mg": 2, "nanoparticle_mass_mg": 80})["result"]
        self.assertEqual(r["encapsulation_efficiency_pct"], 80.0)
        self.assertEqual(r["loading_capacity_pct"], 10.0)

    def test_rejects_impossible_values(self):
        with self.assertRaises(ValidationError):
            analysis.run("encapsulation", {"total_drug_mg": 1, "free_drug_mg": 2, "nanoparticle_mass_mg": 5})


class ReceiptTests(unittest.TestCase):
    def test_same_inputs_give_identical_receipts(self):
        i = {"csv": demo.DATASETS["release_ph74"]()}
        a, b = analysis.run("release_fit", i), analysis.run("release_fit", i)
        self.assertEqual(a["receipt"], b["receipt"])
        self.assertTrue(analysis.verify(a["receipt"], "release_fit", i)["valid"])

    def test_tampering_is_detected(self):
        i = {"csv": demo.DATASETS["release_ph74"]()}
        rc = analysis.run("release_fit", i)["receipt"]
        self.assertFalse(analysis.verify({**rc, "output_sha256": "0" * 64}, "release_fit", i)["valid"])
        j = {"csv": i["csv"].replace("\n4,", "\n4,9")}  # edit one measurement
        v = analysis.verify(rc, "release_fit", j)
        self.assertFalse(v["valid"]); self.assertFalse(v["checks"]["inputs_match"])

    def test_unknown_analysis(self):
        with self.assertRaises(ValidationError):
            analysis.run("nope", {})

    def test_every_demo_dataset_is_deterministic(self):
        for name, fn in demo.DATASETS.items():
            self.assertEqual(fn(), fn(), name)


if __name__ == "__main__":
    unittest.main()
