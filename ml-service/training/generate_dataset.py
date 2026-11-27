"""Generate a literature-grounded synthetic storage dataset.

WHY SYNTHETIC: continuous, labelled storage logs from Nigerian facilities are
not publicly available (the data gap discussed in Chapter 2). Instead, each
record is simulated from published storage recommendations, so the labels
follow known post-harvest physiology rather than random rules.

SOURCES
- Optimal temperature, relative humidity and storage life per crop:
  Lopez Camelo, A. F. (2004). Manual for the preparation and sale of fruits
  and vegetables: From field to market (FAO Agricultural Services Bulletin
  151). FAO, Rome. Table of recommended storage conditions.
- Temperature acceleration of deterioration (Q10 of roughly 2-3 per 10 deg C)
  and chilling injury of tropical crops: Kader, A. A. (Ed.) (2002).
  Postharvest technology of horticultural crops (3rd ed.). University of
  California ANR Publication 3311.

MODEL OF SPOILAGE (documented assumptions, see Chapter 4)
1. Each crop has a reference storage life L_ref at its optimal conditions.
2. Temperatures above the optimum shorten life by Q10^(dT/10).
3. Temperatures below a crop's chilling threshold shorten life (chilling).
4. Humidity outside the optimal band shortens life (shrivel when too dry,
   rot when too wet - yam and onion are most sensitive to high humidity).
5. Warm AND humid conditions (T > 25 deg C and RH > 85 %) add a mould
   penalty - the heat-moisture synergy that motivates the HMI feature.
6. Batch-to-batch variability (cultivar, maturity, handling) is simulated
   with a random multiplier that the model never sees, so the task is not
   perfectly predictable - as in real storage.
7. Fraction of life consumed = storage_days / effective_life:
   < 0.50 -> Low, 0.50-0.90 -> Medium, >= 0.90 -> High.

Usage:  python training/generate_dataset.py --n 5200 --seed 42
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

# opt_t: optimal temperature band (deg C); opt_rh: optimal RH band (%);
# life: reference storage life in days (mid-point of FAO range);
# chill: chilling-injury threshold (deg C); q10; rh_high_k: wet sensitivity.
CROPS = {
    # FAO: mature-green tomato 12.5-15 C, 90-95 %, 14-21 days
    "tomato": dict(opt_t=(12.5, 15.0), opt_rh=(90, 95), life=17.5, chill=10.0, q10=2.5, rh_high_k=0.15),
    # FAO: sweet pepper 7-13 C, 90-95 %, 14-21 days
    "pepper": dict(opt_t=(7.0, 13.0), opt_rh=(90, 95), life=17.5, chill=7.0, q10=2.5, rh_high_k=0.15),
    # FAO: yam 16 C, 70-80 %, 60-210 days
    "yam": dict(opt_t=(14.0, 17.0), opt_rh=(70, 80), life=135.0, chill=12.0, q10=2.0, rh_high_k=0.60),
    # FAO: dry onion 0 C, 65-70 %, 30-240 days
    "onion": dict(opt_t=(0.0, 5.0), opt_rh=(65, 70), life=135.0, chill=-1.0, q10=1.6, rh_high_k=0.60),
    # FAO: late potato 4.5-13 C, 90-95 %, 150-300 days
    "potato": dict(opt_t=(4.5, 13.0), opt_rh=(90, 95), life=225.0, chill=3.0, q10=2.0, rh_high_k=0.20),
}


def effective_life(crop, t, rh, rng_mult):
    p = CROPS[crop]
    lo_t, hi_t = p["opt_t"]
    lo_rh, hi_rh = p["opt_rh"]

    temp_factor = p["q10"] ** (max(0.0, t - hi_t) / 10.0)
    chill_factor = 1.0 + 0.30 * max(0.0, p["chill"] - t)
    rh_factor = 1.0 + 0.25 * max(0.0, lo_rh - rh) / 10.0 + p["rh_high_k"] * max(0.0, rh - hi_rh) / 10.0
    synergy = 1.25 if (t > 25 and rh > 85) else 1.0

    return p["life"] * rng_mult / (temp_factor * chill_factor * rh_factor * synergy)


def sample_conditions(rng, crop):
    """Mix of storage regimes seen in practice."""
    p = CROPS[crop]
    regime = rng.choice(["ambient", "controlled", "wide"], p=[0.5, 0.25, 0.25])
    if regime == "ambient":          # open market / warehouse, Nigerian climate
        t = rng.normal(30, 4)
        rh = rng.normal(70, 15)
    elif regime == "controlled":     # cold room / improved store near optimum
        t = rng.uniform(p["opt_t"][0] - 2, p["opt_t"][1] + 4)
        rh = rng.uniform(p["opt_rh"][0] - 10, min(100, p["opt_rh"][1] + 3))
    else:
        t = rng.uniform(5, 42)
        rh = rng.uniform(35, 100)
    t = float(np.clip(t, 2, 45))
    rh = float(np.clip(rh, 20, 100))
    t, rh = round(t, 1), round(rh, 1)
    # Storage duration is drawn relative to the expected life under these
    # conditions (store keepers hold produce for different lengths of time),
    # giving a spread of fresh, ageing and overdue batches.
    expected = effective_life(crop, t, rh, 1.0)
    max_days = int(np.ceil(expected * 1.4))
    days = int(rng.integers(1, max(3, max_days) + 1))
    return t, rh, days, regime


def label(fraction):
    if fraction < 0.50:
        return "Low"
    if fraction < 0.90:
        return "Medium"
    return "High"


def generate(n, seed):
    rng = np.random.default_rng(seed)
    rows = []
    crops = list(CROPS)
    for i in range(n):
        crop = crops[i % len(crops)]
        t, rh, days, regime = sample_conditions(rng, crop)
        mult = float(rng.lognormal(0, 0.18))       # hidden batch variability
        life = effective_life(crop, t, rh, mult)
        frac = days / life
        rows.append(dict(record_id=i + 1, produce_type=crop, temperature=t, humidity=rh,
                         storage_days=days, storage_regime=regime,
                         life_consumed=round(frac, 3), risk_level=label(frac)))
    df = pd.DataFrame(rows)

    # Inject ~3 % dirty records to exercise the cleaning step (Chapter 3.5):
    # missing values, sensor glitches and impossible readings.
    n_dirty = int(0.03 * n)
    idx = rng.choice(df.index, n_dirty, replace=False)
    for j, k in enumerate(idx):
        kind = j % 4
        if kind == 0:
            df.loc[k, "temperature"] = np.nan
        elif kind == 1:
            df.loc[k, "humidity"] = rng.choice([-5.0, 112.0, 130.0])
        elif kind == 2:
            df.loc[k, "temperature"] = rng.choice([68.0, 85.0, -20.0])
        else:
            df.loc[k, "storage_days"] = -3
    return df.sample(frac=1, random_state=seed).reset_index(drop=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=5200)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default=str(Path(__file__).resolve().parents[1] / "data" / "spoilage_dataset_raw.csv"))
    a = ap.parse_args()
    data = generate(a.n, a.seed)
    data.to_csv(a.out, index=False)
    print(f"Wrote {len(data)} records to {a.out}")
    print(data["risk_level"].value_counts())
    print(data.groupby("produce_type")["risk_level"].value_counts().unstack())
