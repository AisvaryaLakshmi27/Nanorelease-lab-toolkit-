from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import analysis, demo
from .api import create_server


def _table(rows, headers):
    w = [max(len(str(r[i])) for r in [headers] + rows) for i in range(len(headers))]
    line = lambda r: "  ".join(str(c).ljust(w[i]) for i, c in enumerate(r))  # noqa: E731
    return "\n".join([line(headers), "  ".join("-" * x for x in w)] + [line(r) for r in rows])


def _show_release(res):
    rows = [[m["rank"], m["label"], m["r2"], m["aicc"], f"{(m['weight'] or 0):.1%}",
             ", ".join(f"{k}={v}" for k, v in m["params"].items())] for m in res["models"]]
    print(_table(rows, ["#", "model", "R²", "AICc", "weight", "parameters"]))
    print("\n" + res["interpretation"]["summary"])
    mech = res["interpretation"]["mechanism"]
    print(f"Korsmeyer-Peppas n = {mech['korsmeyer_peppas_n']}: {mech['regime']}.")
    if res["t50_h"]:
        print(f"Time to 50% release: {res['t50_h']} h")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="nanorelease", description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("serve", help="start the web dashboard + API")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=8765)
    for name, h in (("fit-release", "fit kinetic models to a CSV (time, replicates...)"),
                    ("fit-dose", "fit a dose-response curve to a CSV (conc, replicates...)")):
        c = sub.add_parser(name, help=h)
        c.add_argument("csv")
    d = sub.add_parser("demo", help="run the full pipeline on synthetic data")
    d.add_argument("--write-data", metavar="DIR", help="also write the synthetic CSVs to DIR")
    args = p.parse_args(argv)

    if args.cmd == "serve":
        srv = create_server(args.host, args.port)
        print(f"nanorelease dashboard: http://{args.host}:{args.port}", flush=True)
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            pass
        return 0

    if args.cmd == "fit-release":
        out = analysis.run("release_fit", {"csv": Path(args.csv).read_text()})
        _show_release(out["result"])
        print("receipt:", out["receipt"]["id"])
        return 0

    if args.cmd == "fit-dose":
        out = analysis.run("dose_response", {"csv": Path(args.csv).read_text()})
        r = out["result"]
        print(f"IC50 = {r['ic50']}  (95% CI {r['ic50_ci95_bootstrap']})  Hill = {r['hill']}  R² = {r['r2']}")
        print("receipt:", out["receipt"]["id"])
        return 0

    if args.write_data:
        Path(args.write_data).mkdir(parents=True, exist_ok=True)
        for name, fn in demo.DATASETS.items():
            (Path(args.write_data) / f"{name}.csv").write_text(fn())
        print(f"wrote {len(demo.DATASETS)} synthetic datasets to {args.write_data}")
    print("== 1. Release kinetics at pH 5.5 (synthetic) ==")
    _show_release(analysis.run("release_fit", {"csv": demo.DATASETS["release_ph55"]()})["result"])
    print("\n== 2. pH-triggered release simulation ==")
    print(analysis.run("simulate_release", {})["result"]["summary"])
    print("\n== 3. Formulation design space ==")
    ds = analysis.run("design_space", {})["result"]
    print(ds["summary"])
    for t in ds["top_designs"][:3]:
        print(f"   pH50={t['ph50']}  steepness={t['steepness']}  kmax={t['k_max_per_h']}/h  "
              f"-> {t['release_target_pct']:.0f}% at target vs {t['leak_blood_pct']:.1f}% leak")
    print("\n== 4. Cell-culture: free drug vs nanoparticle ==")
    arms = {n.replace("dose_", ""): {"csv": demo.DATASETS[n]()} for n in
            ("dose_free_target", "dose_nano_target", "dose_free_normal", "dose_nano_normal")}
    comp = analysis.run("formulation_compare", {"arms": arms})
    for n in comp["result"]["comparison"]["notes"]:
        print("  •", n)
    print("\nEvery result above carries a reproducibility receipt (see README).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
