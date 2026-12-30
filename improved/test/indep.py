"""A second implementation of steps S1 to S5 of log/frozen.txt, written apart from code/ (statsmodels, other data flow).
Used by test_chain.py to compare slopes and sample sizes with code/run_all.py. Default switches only, plus pd_pillar_top and public_sample."""
import numpy as np
import pandas as pd
import statsmodels.api as sm


def frpl_from_ccd(folder):
    lu = pd.read_csv(f"{folder}/ccd_lunch.csv", dtype={"NCESSCH": str})
    me = pd.read_csv(f"{folder}/ccd_membership.csv", dtype={"NCESSCH": str})
    lu = lu.query("DATA_GROUP == 'Free and Reduced-price Lunch Table'")
    fr = lu[lu.LUNCH_PROGRAM == "Free lunch qualified"].set_index("NCESSCH").STUDENT_COUNT
    rp = lu[lu.LUNCH_PROGRAM == "Reduced-price lunch qualified"].set_index("NCESSCH").STUDENT_COUNT
    tot = me[me.TOTAL_INDICATOR == "Education Unit Total"].set_index("NCESSCH").STUDENT_COUNT
    t = pd.concat({"fr": fr, "rp": rp, "tot": tot}, axis=1).dropna()
    t = t[(t.fr >= 0) & (t.rp >= 0) & (t.tot > 0)]
    s = (t.fr + t.rp) / t.tot
    return s[s.between(0, 1)]


def fill(df, col, rows):
    obs = df[rows & df[col].notna()]
    for key in ["leaid", "county_fips"]:
        m = obs.groupby(key)[col].mean()
        hole = rows & df[col].isna()
        df.loc[hole, col] = df.loc[hole, key].map(m)
    hole = rows & df[col].isna()
    df.loc[hole, col] = obs[col].mean()


def build(folder, pd_top="effective", public_sample="common_observed"):
    fr = pd.read_csv(f"{folder}/frame.csv", dtype={"invite_id": str, "ncessch": str, "leaid": str, "county_fips": str},
                     keep_default_na=False, na_values=[""])
    sv = pd.read_csv(f"{folder}/survey.csv", dtype={"invite_id": str})
    is_pub = fr.frame_sector != "private"
    ccd = frpl_from_ccd(folder)
    fr["frpl"] = fr.nlsd_frpl_share
    gap = fr.frpl.isna() & is_pub
    fr.loc[gap, "frpl"] = fr.loc[gap, "ncessch"].map(ccd)
    fr["mf"] = (is_pub & fr.frpl.isna()).astype(int)
    fr["ms"] = (is_pub & fr.seda_achievement.isna()).astype(int)
    fill(fr, "frpl", is_pub)
    fill(fr, "seda_achievement", is_pub)
    fr["linc"] = np.log(fr.bg_median_income * 1000)
    allrows = pd.Series(True, index=fr.index)
    fr["mi"] = fr.linc.isna().astype(int)
    fill(fr, "linc", allrows)
    for c in ["bg_poverty_rate", "bg_white_share", "bg_black_share", "bg_hispanic_share", "bg_asian_share"]:
        fr["m_" + c] = fr[c].isna().astype(int)
        fill(fr, c, allrows)
    fr["priv"] = (~is_pub).astype(int)
    fr["frpl_l"] = fr.frpl.where(is_pub, 0.0)
    fr["resp"] = fr.invite_id.isin(sv.invite_id).astype(int)
    X = sm.add_constant(fr[["frpl_l", "bg_poverty_rate", "linc", "bg_white_share", "bg_black_share", "bg_asian_share", "priv"]])
    ps = sm.Logit(fr.resp, X).fit(disp=0, method="newton", maxiter=100).predict(X)
    fr["ps"] = ps
    R = fr[fr.resp == 1].copy()
    w = 1 / R.ps
    lo, hi = w.quantile(0.01, interpolation="linear"), w.quantile(0.99, interpolation="linear")
    w = w.clip(lo, hi)
    R["w"] = w / w.sum() * len(R)
    d = sv.merge(R, on="invite_id", how="inner")
    assert len(d) == len(sv)
    # pillars
    pol = d.policy_status
    ntop = d[[c for c in d.columns if c.startswith("pol_topic_")]].fillna(0).sum(axis=1)
    pill = pd.DataFrame({
        "pol": np.select([pol.isna(), pol.isin([2, 3]) & (ntop >= 3), pol.isin([2, 3])], [np.nan, 2, 1], 0),
        "stu": np.where(d.student_stance.isna(), np.nan, d.student_stance.eq(1) * 1.0),
        "tea": d[[f"teach_use_{y}" for y in (2022, 2023, 2024, 2025)]].mean(axis=1),
        "pri": d[["pr_use_admin", "pr_use_data", "pr_use_pd", "pr_use_meetings"]].eq(1).mean(axis=1),
        "fut": np.where(d.future_integration.isna(), np.nan, d.future_integration.ge(4) * 1.0),
        "tut": np.where(d.tutoring_license.isna(), np.nan, d.tutoring_license.eq(1) * 1.0),
    })
    top = d.pd_effective.ge(4) if pd_top == "effective" else d.pd_staff25_2h.eq(1)
    pill["pdv"] = np.select([d.pd_by_june2025.isna(), d.pd_by_june2025.eq(1) & top, d.pd_by_june2025.eq(1)], [np.nan, 2, 1], 0)
    W = d.w.values
    Z = pill.copy()
    for c in pill:
        ok = pill[c].notna().values
        m = np.average(pill[c][ok], weights=W[ok])
        s = np.sqrt(np.average((pill[c][ok] - m) ** 2, weights=W[ok]))
        Z[c] = (pill[c] - m) / s
    agg = Z.fillna(0).mean(axis=1).where(Z.notna().any(axis=1))
    ok = agg.notna().values
    m = np.average(agg[ok], weights=W[ok])
    s = np.sqrt(np.average((agg[ok] - m) ** 2, weights=W[ok]))
    d["idx"] = (agg - m) / s
    d["sector"] = d.school_type
    pubs = d.sector.isin(["public", "charter"])
    if public_sample == "common_observed":
        pubs = pubs & (d.mf == 0) & (d.ms == 0)
    elif public_sample == "nlsd_linked":
        pubs = pubs & (d.nlsd_linked == 1)
    return d, pubs


def slope(d, rows, x, miss, standardize):
    s = d[rows & d.idx.notna()].copy()
    v = s[x]
    if standardize:
        mu = np.average(v, weights=s.w)
        v = (v - mu) / np.sqrt(np.average((v - mu) ** 2, weights=s.w))
    cols = {"x": v}
    if s[miss].nunique() > 1:
        cols["m"] = s[miss]
    X = sm.add_constant(pd.DataFrame(cols))
    r = sm.WLS(s.idx, X, weights=s.w).fit(cov_type="HC1")
    return r.params["x"], r.bse["x"], len(s)


def main_slopes(folder, **kw):
    d, pubs = build(folder, **kw)
    allm = d.sector.isin(["public", "charter", "private"])
    return {
        "FRPL share": slope(d, pubs, "frpl", "mf", True),
        "FRPL share raw": slope(d, pubs, "frpl", "mf", False),
        "SEDA achievement": slope(d, pubs, "seda_achievement", "ms", True),
        "Log neighborhood median income, all schools": slope(d, allm, "linc", "mi", True),
    }
