# Methods

## Release kinetics (`kinetics.py`)
Cumulative release F(t), in percent, is fitted to

| Model | Equation | Parameters |
|---|---|---|
| Zero-order | F = k·t | k |
| First-order | F = Fmax(1 − e^(−kt)) | Fmax, k |
| Higuchi | F = kH·√t | kH |
| Korsmeyer-Peppas | F = k·tⁿ | k, n |
| Hixson-Crowell | F = 100(1 − (1 − kt)³) | k |
| Weibull | F = Fmax(1 − e^(−(t/td)^b)) | Fmax, td, b |

Fitting is least squares on replicate means. Each parameter has physical bounds and is optimised
through a logistic transform (log-scaled for rates), so the optimiser cannot leave the valid region.

**Model selection** uses AICc = n·ln(RSS/n) + 2k + 2k(k+1)/(n−k−1). Models with n − k − 1 ≤ 0 get no
score (too little data) rather than a misleading one. **Akaike weights** wᵢ ∝ exp(−ΔAICcᵢ/2) express
relative support; below 60% the tool warns that several models are comparable.

**Korsmeyer-Peppas exponent** (spheres): n ≤ 0.43 Fickian diffusion; 0.43 < n < 0.85 anomalous
transport; n ≥ 0.85 Case-II. Strictly defined for the first ~60% of release; reported with a caveat.

## Dose-response (`doseresponse.py`)
y = bottom + (top − bottom) / (1 + (x/IC50)^hill), fitted in log10(x). Zero-dose wells are controls
and excluded from the curve. The IC50 interval is a seeded residual bootstrap (shrinkage-corrected).
Measured coverage is in the README.

## Selectivity (`formulation.py`)
SI = IC50(normal cells) / IC50(target cells). Selectivity gain = SI(nano) / SI(free).

## pH-triggered release (`simulate.py`)
Compartments Dnp (in particle), Dfree, Dcl (cleared), as fractions of dose:
dDnp/dt = −k(pH)·Dnp; dDfree/dt = k(pH)·Dnp − kclear·Dfree; dDcl/dt = kclear·Dfree, with
k(pH) = kmin + (kmax − kmin) / (1 + 10^(s·(pH − pH50))). Integrated with RK4 (h = 0.025 h).
Cumulative release has the closed form 1 − (1−burst)e^(−kt); tests assert the integrator matches it
and conserves mass. The design-space search evaluates the closed form on a 378-point grid.

## Reproducibility receipts (`provenance.py`)
Inputs and outputs are canonicalised (sorted keys, floats rounded to 9 significant digits) and
hashed with SHA-256. The receipt id hashes (version, kind, input hash, output hash). Verification
re-runs the analysis and compares all three. This works because every step is deterministic.
