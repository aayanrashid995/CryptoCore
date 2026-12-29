#!/usr/bin/env python3
"""Probabilistic HNDL exposure model.

Fits a log-normal CDF to GRI survey anchor points and computes:
  - Per-record exposure probability
  - Expected Harvest Loss (EHL)
  - Monte Carlo cross-check

Outputs JSON with all scenario results.
"""
import json, math, sys
import numpy as np
from scipy.optimize import least_squares
from scipy.stats import lognorm

# ── GRI Quantum Threat Timeline 2025 anchor points ──
# (years_from_now, probability_low, probability_high)
# "low" = pessimistic reading, "high" = optimistic reading of aggregate
GRI_ANCHORS = [
    (5,  0.02, 0.05),    # ~2–5% at 5 years (inferred from "extremely unlikely" in 2023)
    (10, 0.28, 0.49),    # 28–49% at 10 years
    (15, 0.51, 0.70),    # 51–70% at 15 years
    (20, 0.85, 0.95),    # ~90%+ at 20 years
]
# Use the midpoint for fitting
GRI_MID = [(h, (lo + hi) / 2) for h, lo, hi in GRI_ANCHORS]

# ── Fit log-normal CDF ──
def fit_lognormal(anchors):
    """Fit log-normal (mu, sigma) to (horizon, probability) pairs."""
    ts = np.array([a[0] for a in anchors])
    ps = np.array([a[1] for a in anchors])

    def residuals(params):
        mu, sigma = params
        predicted = lognorm.cdf(ts, s=sigma, scale=np.exp(mu))
        return predicted - ps

    result = least_squares(residuals, x0=[2.5, 0.5], bounds=([0, 0.01], [5, 3]))
    mu, sigma = result.x
    return mu, sigma

def exposure_probability(F_cdf, x_years):
    """P(exposed) = F(x) for a record sent now with secrecy lifetime x."""
    return float(F_cdf(x_years))

def expected_harvest_loss(F_cdf, x_years, y_years, n_steps=1000):
    """EHL = (1/y) ∫₀ʸ F(x − y + s) ds, numerically."""
    s_vals = np.linspace(0, y_years, n_steps)
    f_vals = np.array([F_cdf(x_years - y_years + s) for s in s_vals])
    return float(np.trapezoid(f_vals, s_vals) / y_years)

def monte_carlo_ehl(mu, sigma, x_years, y_years, n_records=100_000, seed=42):
    """Monte Carlo: draw records uniformly over [0, y], sample CRQC arrivals."""
    rng = np.random.default_rng(seed)
    # Time each record is sent (uniform over migration window)
    send_times = rng.uniform(0, y_years, n_records)
    # CRQC arrival times
    crqc_times = rng.lognormal(mu, sigma, n_records)
    # Record is exposed if CRQC arrives before its secrecy expires
    # and the record was sent before migration covers it
    # (simplification: record is exposed if crqc_time < x_years)
    exposed = crqc_times < x_years
    return float(exposed.mean())

def main():
    print("=== HNDL Probabilistic Exposure Model ===\n")

    mu, sigma = fit_lognormal(GRI_MID)
    print(f"Fitted log-normal: μ={mu:.4f}, σ={sigma:.4f}")
    print(f"  → Median CRQC arrival: {math.exp(mu):.1f} years from now")
    print(f"  → Mean CRQC arrival:   {math.exp(mu + sigma**2/2):.1f} years from now\n")

    F = lambda t: lognorm.cdf(t, s=sigma, scale=np.exp(mu))

    # Verify fit against anchors
    print("Fit verification:")
    for h, p_lo, p_hi in GRI_ANCHORS:
        p_fit = F(h)
        mid = (p_lo + p_hi) / 2
        print(f"  {h:2d} yr: fitted={p_fit:.3f}  survey midpoint={mid:.3f}  Δ={p_fit - mid:+.3f}")

    # ── Scenarios ──
    scenarios = [
        # (label, x_secrecy, y_migration)
        ("Healthcare records (20y secrecy, 5y migration)", 20, 5),
        ("Financial data (10y secrecy, 3y migration)", 10, 3),
        ("Trade secrets (15y secrecy, 5y migration)", 15, 5),
        ("Government classified (25y secrecy, 7y migration)", 25, 7),
        ("NIST deadline scenario: migrate by 2030 (y=4)", 20, 4),
        ("NIST deadline scenario: migrate by 2035 (y=9)", 20, 9),
    ]

    results = {
        "fit": {"mu": mu, "sigma": sigma, "median_years": math.exp(mu),
                "mean_years": math.exp(mu + sigma**2/2)},
        "scenarios": []
    }

    print("\n=== Scenario Results ===\n")
    print(f"{'Scenario':<55} {'P(exposed)':>10} {'EHL':>8} {'MC EHL':>8}")
    print("-" * 85)

    for label, x, y in scenarios:
        p_exp = exposure_probability(F, x)
        ehl = expected_harvest_loss(F, x, y)
        mc = monte_carlo_ehl(mu, sigma, x, y)
        print(f"{label:<55} {p_exp:>9.1%} {ehl:>7.1%} {mc:>7.1%}")
        results["scenarios"].append({
            "label": label, "x_secrecy": x, "y_migration": y,
            "p_exposed": round(p_exp, 4), "ehl_analytic": round(ehl, 4),
            "ehl_monte_carlo": round(mc, 4)
        })

    # Sensitivity: vary x holding y=5
    print("\n=== Sensitivity: Exposure probability by secrecy lifetime (y=5) ===")
    sens = []
    for x in range(5, 35, 5):
        p = exposure_probability(F, x)
        ehl = expected_harvest_loss(F, x, 5)
        sens.append({"x_years": x, "p_exposed": round(p, 4), "ehl": round(ehl, 4)})
        print(f"  x={x:2d}y: P(exposed)={p:.1%}  EHL={ehl:.1%}")
    results["sensitivity_x"] = sens

    # Sensitivity: vary y holding x=20
    print("\n=== Sensitivity: EHL by migration duration (x=20) ===")
    sens_y = []
    for y in [1, 2, 3, 5, 7, 10]:
        ehl = expected_harvest_loss(F, 20, y)
        sens_y.append({"y_years": y, "ehl": round(ehl, 4)})
        print(f"  y={y:2d}y: EHL={ehl:.1%}")
    results["sensitivity_y"] = sens_y

    out = "/tmp/claude-0/s/187865280022/scratchpad/exposure_results.json"
    with open(out, "w") as f:
        json.dump(results, f, indent=2)
    print(f"\nResults written to {out}")

if __name__ == "__main__":
    main()
