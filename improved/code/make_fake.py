"""Write MADE-UP input files shaped as the paper describes its data. Nothing here is the authors' data or a real file.

Usage: python3 code/make_fake.py <out folder> [--seed N]

Shapes follow the paper: an invitation frame of public (with charter) and private schools from the CCD and PSS universes,
1,254 retained principals (1,085 public of which 87 charter, 143 private, 26 other), NLSD links missing for many charter and
private schools, CCD-shaped lunch and membership files to fill FRPL share, blanks in items. The generator's own coefficients
are ours and carry no meaning.
"""
import argparse
import os

import numpy as np
import pandas as pd

N_FRAME = 73239
N_PUBLIC_TRAD, N_CHARTER, N_PRIVATE, N_OTHER = 998, 87, 143, 26


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--seed", type=int, default=5038)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    rng = np.random.default_rng(a.seed)

    # ---- frame ----
    sector = rng.choice(["public", "charter", "private"], size=N_FRAME, p=[0.76, 0.09, 0.15])
    n = N_FRAME
    state = rng.integers(1, 52, size=n)
    lea = np.array([f"{s:02d}{rng.integers(0, 400):05d}" for s in state])
    county = np.array([f"{s:02d}{rng.integers(1, 60):03d}" for s in state])
    ncessch = np.array([f"{l}{i:05d}" for i, l in enumerate(lea)])  # unique: i < 100000
    ppin = np.array([f"A{i:07d}" for i in rng.permutation(n)])
    is_pub = sector != "private"
    ncessch = np.where(is_pub, ncessch, "")
    ppin = np.where(is_pub, "", ppin)
    invite_id = np.array([f"INV{i:06d}" for i in rng.permutation(n)])

    state_eff = rng.normal(0, 0.3, 52)
    lea_eff = rng.normal(0, 0.1, n)
    frpl = np.clip(rng.beta(2.0, 1.6, n), 0, 1)
    income = np.exp(rng.normal(np.log(68) - 0.9 * (frpl - 0.55), 0.38))  # thousands of dollars
    poverty = np.clip(30 * frpl + rng.normal(0, 6, n), 0, 100)
    black = np.clip(rng.gamma(0.6, 22, n) + 8 * (frpl - 0.5), 0, 100)
    hisp = np.clip(rng.gamma(0.8, 24, n) + 10 * (frpl - 0.5), 0, 100)
    asian = np.clip(rng.gamma(0.5, 10, n), 0, 100)
    tot = black + hisp + asian
    scale = np.where(tot > 95, 95 / tot, 1.0)
    black, hisp, asian = black * scale, hisp * scale, asian * scale
    white = np.clip(100 - black - hisp - asian - rng.uniform(0, 4, n), 0, 100)
    seda = rng.normal(0.35 - 0.8 * frpl, 0.3)
    enrol = np.round(np.exp(rng.normal(6.15, 0.65, n)))
    arm = rng.choice(["none", "5", "10", "20"], size=n, p=[0.25, 0.25, 0.25, 0.25])
    high_school = rng.random(n) < 0.17

    nlsd_linked = np.where(sector == "public", rng.random(n) < 0.95, np.where(sector == "charter", rng.random(n) < 0.6, False))
    frpl_nlsd = np.where(nlsd_linked, np.round(frpl, 4), np.nan)
    seda_obs = np.where(is_pub & ~high_school & (rng.random(n) < np.where(sector == "charter", 0.75, 0.97)), np.round(seda, 4), np.nan)
    bg_miss = rng.random(n) < 0.02

    def bgcol(x, d=2):
        return np.where(bg_miss, np.nan, np.round(x, d))

    frame = pd.DataFrame({
        "invite_id": invite_id, "ncessch": ncessch, "ppin": ppin, "frame_sector": sector,
        "state_fips": state, "leaid": np.where(is_pub, lea, ""), "county_fips": county, "incentive_arm": arm,
        "nlsd_linked": nlsd_linked.astype(int), "nlsd_frpl_share": frpl_nlsd,
        "enrollment": np.where(nlsd_linked | (sector == "private"), enrol, np.nan),
        "seda_achievement": seda_obs,
        "bg_poverty_rate": bgcol(poverty), "bg_median_income": bgcol(income, 3),
        "bg_white_share": bgcol(white), "bg_black_share": bgcol(black),
        "bg_hispanic_share": bgcol(hisp), "bg_asian_share": bgcol(asian),
    })

    # ---- CCD-shaped long files (public and charter schools only; a few absent) ----
    in_ccd = is_pub & (rng.random(n) > 0.05)
    idx = np.where(in_ccd)[0]
    free = np.round(enrol * frpl * 0.85)
    red = np.round(enrol * frpl) - free
    rows_l, rows_m = [], []
    for i in idx:
        base = {"SCHOOL_YEAR": "2023-2024", "FIPST": f"{state[i]:02d}", "LEAID": lea[i], "NCESSCH": ncessch[i]}
        rows_l += [dict(base, DATA_GROUP="Free and Reduced-price Lunch Table", LUNCH_PROGRAM="Free lunch qualified",
                        TOTAL_INDICATOR="Category Set A", STUDENT_COUNT=free[i]),
                   dict(base, DATA_GROUP="Free and Reduced-price Lunch Table", LUNCH_PROGRAM="Reduced-price lunch qualified",
                        TOTAL_INDICATOR="Category Set A", STUDENT_COUNT=red[i]),
                   dict(base, DATA_GROUP="Free and Reduced-price Lunch Table", LUNCH_PROGRAM="No Category Codes",
                        TOTAL_INDICATOR="Education Unit Total", STUDENT_COUNT=free[i] + red[i]),
                   dict(base, DATA_GROUP="Direct Certification", LUNCH_PROGRAM="Not Applicable",
                        TOTAL_INDICATOR="Education Unit Total", STUDENT_COUNT=np.round(free[i] * 0.7))]
        g = np.round(enrol[i] / 2)
        rows_m += [dict(base, GRADE="No Category Codes", RACE_ETHNICITY="No Category Codes", SEX="No Category Codes",
                        TOTAL_INDICATOR="Education Unit Total", STUDENT_COUNT=enrol[i]),
                   dict(base, GRADE="Grade 1", RACE_ETHNICITY="White", SEX="Female",
                        TOTAL_INDICATOR="Category Set A - By Race/Ethnicity; Sex; Grade", STUDENT_COUNT=g),
                   dict(base, GRADE="No Category Codes", RACE_ETHNICITY="No Category Codes", SEX="Male",
                        TOTAL_INDICATOR="Subtotal 4 - By Grade", STUDENT_COUNT=g)]
    lunch = pd.DataFrame(rows_l)
    memb = pd.DataFrame(rows_m)
    # a few suppressed counts, as in CCD
    lunch.loc[rng.random(len(lunch)) < 0.01, "STUDENT_COUNT"] = -1

    # ---- respondents: selection on observables within sector strata ----
    zinc = (np.log(income) - np.log(income).mean()) / np.log(income).std()
    pr = 1 / (1 + np.exp(-(-0.4 + 1.5 * (frpl - 0.55) - 0.5 * zinc - 0.02 * (white - 65))))
    chosen = []
    for sec, k in [("public", N_PUBLIC_TRAD), ("charter", N_CHARTER), ("private", N_PRIVATE)]:
        pool = np.where(sector == sec)[0]
        p = pr[pool] / pr[pool].sum()
        chosen.append(rng.choice(pool, size=k, replace=False, p=p))
    pub_ch = np.concatenate(chosen)
    rest = np.setdiff1d(np.arange(n), pub_ch)
    other = rng.choice(rest, size=N_OTHER, replace=False)
    resp = np.concatenate([pub_ch, other])
    stype = np.concatenate([np.full(N_PUBLIC_TRAD, "public"), np.full(N_CHARTER, "charter"),
                            np.full(N_PRIVATE, "private"), np.full(N_OTHER, "other")])

    # latent integration (our coefficients, no meaning)
    zf = (frpl - 0.55) / 0.26
    sec_eff = np.where(stype == "charter", -0.3, np.where(stype == "private", -0.45, 0.0))
    L = (-0.25 * zf[resp] + sec_eff + state_eff[state[resp]] + lea_eff[resp] + rng.normal(0, 1, len(resp)))
    m = len(resp)

    def bern(x, shift):
        return (rng.random(m) < 1 / (1 + np.exp(-(x + shift)))).astype(float)

    pol_status = np.where(bern(L, 0.2) == 1, rng.choice([2, 3], m), rng.choice([0, 1], m, p=[0.8, 0.2]))
    topics = {f: np.where(pol_status >= 2, bern(L, 0.3), np.nan) for f in
              ["pol_topic_privacy", "pol_topic_honesty", "pol_topic_sped", "pol_topic_access", "pol_topic_filter"]}
    stance = np.where(bern(L, -0.1) == 1, 1, rng.choice([2, 3], m, p=[0.9, 0.1]))
    years = {}
    prev = np.zeros(m)
    for y, s in zip([2022, 2023, 2024, 2025], [-3.0, -1.0, 0.8, 2.5]):
        cur = np.maximum(prev, bern(L, s))
        years[f"teach_use_{y}"] = cur
        prev = cur
    pr_use = {f: bern(L, s) for f, s in zip(["pr_use_admin", "pr_use_data", "pr_use_pd", "pr_use_meetings"], [0.5, -0.2, -0.5, 0.2])}
    future = np.clip(np.round(3 + 0.9 * L + rng.normal(0, 0.8, m)), 1, 5)
    tutor = np.where(bern(L, -1.2) == 1, 1, rng.choice([2, 3], m, p=[0.85, 0.15]))
    pd_yes = bern(L, 0.6)
    pd_eff = np.where(pd_yes == 1, np.clip(np.round(3 + 0.7 * L + rng.normal(0, 0.9, m)), 1, 5), np.nan)
    pd_25 = np.where(pd_yes == 1, bern(L, -0.3), np.nan)

    # reported type: mostly the frame's, recoded for the frame-source switch
    survey = pd.DataFrame({
        "ResponseId": [f"R_{rng.integers(0, 16**12):012x}" for _ in range(m)],
        "invite_id": invite_id[resp], "school_type": stype,
        "policy_status": pol_status, **topics, "student_stance": stance, **years, **pr_use,
        "future_integration": future, "tutoring_license": tutor,
        "pd_by_june2025": pd_yes, "pd_effective": pd_eff, "pd_staff25_2h": pd_25,
    })
    # item blanks (about 3 percent per item)
    for c in survey.columns[3:]:
        survey.loc[rng.random(m) < 0.03, c] = np.nan
    survey = survey.sample(frac=1, random_state=int(rng.integers(0, 10**6))).reset_index(drop=True)
    # principal-use checks: Qualtrics-style blank for unchecked
    for c in ["pr_use_admin", "pr_use_data", "pr_use_pd", "pr_use_meetings"]:
        survey[c] = survey[c].where(survey[c] == 1)

    frame.to_csv(os.path.join(a.out, "frame.csv"), index=False)
    lunch.to_csv(os.path.join(a.out, "ccd_lunch.csv"), index=False)
    memb.to_csv(os.path.join(a.out, "ccd_membership.csv"), index=False)
    survey.to_csv(os.path.join(a.out, "survey.csv"), index=False)
    print(f"made-up files written to {a.out}: frame {len(frame)}, survey {len(survey)}, lunch {len(lunch)}, membership {len(memb)}")


if __name__ == "__main__":
    main()
