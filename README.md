# nanorelease lab

**Open-source analysis toolkit and live web lab for nanoparticle drug delivery experiments.**
Fit drug-release kinetics, design pH-triggered release, compare free drug against the nanoparticle
formulation in cell culture, and get a **reproducibility receipt** for every number.

[![CI](https://github.com/AisvaryaLakshmi27/nanorelease-lab/actions/workflows/ci.yml/badge.svg)](https://github.com/AisvaryaLakshmi27/nanorelease-lab/actions)
![python](https://img.shields.io/badge/python-3.10%2B-blue) ![deps](https://img.shields.io/badge/dependencies-0-brightgreen) ![license](https://img.shields.io/badge/license-MIT-lightgrey)

<!-- Add a screenshot after you run `make serve`: docs/dashboard.png -->
<!-- ![dashboard](docs/dashboard.png) -->

## Why this exists

I worked on **drug-loaded nanoparticles for targeted release**, tested in microbial and mammalian
cell culture. The analysis step was always the same chore: paste release data into a spreadsheet,
try several kinetic models, eyeball R², then redo the IC50 curves by hand. That workflow has three
real problems:

1. **R² always rewards the model with the most parameters.** Model *selection* needs a penalty.
2. **A fit that "looks right" can hide a wrong mechanism claim.** You need to know how confident the choice really is.
3. **Nobody can re-check a spreadsheet.** There is no proof the figure in the report came from that data.

nanorelease lab fixes all three, with no dependencies and a UI you can open in one command.

## What it does

| Module | What you get |
|---|---|
| **Release kinetics** | Fits zero-order, first-order, Higuchi, Korsmeyer-Peppas, Hixson-Crowell and Weibull. Ranks them by **AICc** and reports **Akaike weights**, so you see *how sure* the winner is. Reads the Korsmeyer-Peppas exponent as a transport regime (Fickian / anomalous / Case-II). |
| **pH-trigger designer** | A three-compartment ODE (RK4) for acid-triggered release (blood pH 7.4 vs tumour / endosome pH 5-6.5), with a mass-balance check. A **design-space search** finds formulations that release ≥ X% at pH 5.5 while leaking ≤ Y% at pH 7.4. |
| **Dose-response** | 4-parameter logistic (Hill) fit for mammalian viability or microbial inhibition; IC50 with a seeded bootstrap interval. |
| **Free vs nanoparticle** | Potency fold-change and **selectivity index** (normal vs target cells) for both formulations. |
| **Encapsulation** | Encapsulation efficiency and loading capacity. |
| **Reproducibility receipts** | Every result carries SHA-256 hashes of its inputs and outputs. `/v1/verify` re-runs the analysis from scratch and confirms the result is identical. |

## Try it in 30 seconds

```bash
git clone https://github.com/AisvaryaLakshmi27/nanorelease-lab
cd nanorelease-lab
pip install -e .            # zero third-party dependencies

python -m nanorelease demo  # full pipeline in the terminal
python -m nanorelease serve # open http://127.0.0.1:8765
```
Without make (Windows):
```cmd
python -m unittest discover -s tests -v
python -m nanorelease demo
python -m nanorelease serve --port 8765
```
Analyse your own data from the command line:

```bash
python -m nanorelease fit-release my_release.csv   # time_h, rep1, rep2, rep3...
python -m nanorelease fit-dose    my_viability.csv # conc_uM, rep1, rep2, rep3...
```

## Example output (synthetic data)

```text
#  model             R²        AICc      weight  parameters
1  Weibull           0.999859  -6.23698  100.0%  Fmax=91.6225, td=9.12214, b=1.36513
2  First-order       0.989705  32.4179   0.0%    Fmax=94.1893, k=0.0983567
...
At 24 h: 100% released at pH 5.5 versus 18% at pH 7.4 (5.5× selectivity).
Nanoparticle formulation is 4.4× more potent on target cells.
Encapsulation changes the selectivity index 12.4×.
```

Akaike weights are deliberately honest. On the pH 7.4 demo curve, first-order wins with 82% weight
and Weibull keeps 18%, and the tool tells you not to over-interpret the choice.

## How I know it is correct

The bundled demo data is **synthetic**: generated from known models with a fixed seed, so the tool's
answers can be checked against the truth. It is clearly labelled as synthetic in every file.

| Check | Truth | Recovered |
|---|---|---|
| Weibull release, Fmax / td / b | 92 / 9 / 1.35 | 91.6 / 9.12 / 1.37 |
| Weibull wins model selection | n/a | Akaike weight > 95% |
| IC50 over 15 noisy experiments | 2.5 µM | within 10% every time |
| RK4 ODE vs closed form at 24 h | exact | agree to 1e-4 %, mass balance < 1e-9 |
| Tampered data or output | n/a | receipt verification fails |

30 automated tests cover these, plus input validation and the HTTP API.

**A limitation I measured instead of hiding:** `python benchmarks/ci_coverage.py` runs 60 simulated
experiments. The IC50 point estimate was accurate (median error 1.9%, worst 7.7%), but the nominal
95% bootstrap interval covered the true value only **87%** of the time, which is the known
over-confidence of the percentile bootstrap with ~9 concentrations. Treat the interval as approximate.

## API

| Method | Path | |
|---|---|---|
| GET | `/` | the web dashboard |
| POST | `/v1/analyze` | `{"kind": "...", "inputs": {...}}` → `{result, receipt}` |
| POST | `/v1/verify` | `{"receipt", "kind", "inputs"}` → `{"valid": true}` |
| GET | `/v1/demo/{name}` | synthetic example CSVs |

`kind` is one of `release_fit`, `dose_response`, `formulation_compare`, `simulate_release`,
`design_space`, `encapsulation`. Inputs accept either `{"csv": "..."}` or `{"x": [...], "replicates": [[...]]}`.

## Design choices

* **Zero dependencies.** Even the optimiser (a bounded, multi-start Nelder-Mead) is written from scratch, so the whole toolkit is auditable and runs anywhere.
* **Deterministic.** No hidden randomness: bootstrap is seeded, fits are multi-start from a fixed lattice. That is what makes receipts possible.
* **One entry point.** CLI, API and dashboard all call `analysis.run`, so they cannot disagree.
* **Fail loudly on bad input.** Typed validation errors become clean `400` responses.

Details and equations: [`docs/METHODS.md`](docs/METHODS.md).

## Layout

```
src/nanorelease/
  kinetics.py      six release models, AICc ranking, Akaike weights
  doseresponse.py  4PL fit + bootstrap
  simulate.py      pH-triggered release ODE + design-space search
  formulation.py   encapsulation metrics, free-vs-nano comparison
  provenance.py    reproducibility receipts
  optimize.py      Nelder-Mead + bounded multi-start fitting
  analysis.py      the single entry point
  api.py / dashboard.py / __main__.py
tests/             30 tests    benchmarks/   interval-coverage measurement
```

## Limitations

* Demo data is synthetic; this repo makes no biological claim. Bring your own measurements.
* Release models are empirical; the Korsmeyer-Peppas regime is a hint, not proof of mechanism.
* The pH-trigger model is a deliberately simple single-switch abstraction, not a polymer-physics simulation.
* Not validated for clinical or regulatory use.

## About the author

**Aisvarya Lakshmi Ganesan** — B.Tech in Biotechnology (Karpagam Academy of Higher Education, 2026) and former TEEP research intern at National Chung Cheng University (NCCU). I worked on nanoparticles tested in mammalian cell culture, and built this toolkit to make nanorelease analysis reproducible.

- **Email:** aisvaryalakshmi2705@gmail.com

## License

MIT
