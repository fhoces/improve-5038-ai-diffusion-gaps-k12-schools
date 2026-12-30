"""Steps S1 to S6 of log/frozen.txt: covariates, response weights, pillars, index, regressions.

Written from the paper's text (sections 3, 6, footnotes 3 and 4, Appendix A.1, notes of Tables A.2, C.1, C.2 and Figures 3, 4, C.1).
Never run on the authors' data, which are private.
"""
import json
import os
import sys

import numpy as np
import pandas as pd

LOGIT_VARS = ["frpl_share", "bg_poverty_rate", "income_term", "bg_white_share", "bg_black_share", "bg_asian_share", "private"]
CONTROL_RACE = ["bg_black_share", "bg_hispanic_share", "bg_asian_share"]
PILLARS = ["p_policy", "p_student", "p_teacher", "p_principal", "p_future", "p_tutor", "p_pd"]


def stop(msg):
    sys.stderr.write("STOP: " + msg + "\n")
    sys.exit(2)


def load_settings(path, overrides=None):
    with open(path) as f:
        s = json.load(f)
    sw = {k: v["value"] for k, v in s["switches"].items()}
    for k, v in (overrides or {}).items():
        if k not in sw:
            stop(f"unknown switch {k}")
        opts = s["switches"][k]["options"]
        if isinstance(opts[0], bool):
            v = str(v).lower() in ("1", "true", "yes")
        if v not in opts:
            stop(f"switch {k}: {v} not in {opts}")
        sw[k] = v
    return s, sw


def read_inputs(folder):
    need = ["frame.csv", "survey.csv", "ccd_lunch.csv", "ccd_membership.csv"]
    for f in need:
        if not os.path.exists(os.path.join(folder, f)):
            stop(f"input missing: {f} in the inputs folder")
    ids = {"invite_id": str, "ncessch": str, "ppin": str, "leaid": str, "county_fips": str, "NCESSCH": str, "LEAID": str}
    frame = pd.read_csv(os.path.join(folder, "frame.csv"), dtype=ids, keep_default_na=False, na_values=[""])
    survey = pd.read_csv(os.path.join(folder, "survey.csv"), dtype={"invite_id": str})
    lunch = pd.read_csv(os.path.join(folder, "ccd_lunch.csv"), dtype=ids)
    memb = pd.read_csv(os.path.join(folder, "ccd_membership.csv"), dtype=ids)
    return frame, survey, lunch, memb


# ---------------- S1 covariates ----------------
def ccd_frpl(lunch, memb, cap="drop_above_1"):
    """FRPL share from CCD long files: (free + reduced-price qualified) / total membership.
    Read on 29 December 2026 by the second check on the real 2023-24 CCD lunch file and the head of the membership file."""
    l = lunch[(lunch["DATA_GROUP"] == "Free and Reduced-price Lunch Table")
              & (lunch["LUNCH_PROGRAM"].isin(["Free lunch qualified", "Reduced-price lunch qualified"]))]
    l = l[l["STUDENT_COUNT"] >= 0]  # negative codes are suppressed or missing in CCD
    num = l.groupby("NCESSCH")["STUDENT_COUNT"].agg(["sum", "count"])
    num = num[num["count"] == 2]["sum"]  # both categories reported
    m = memb[memb["TOTAL_INDICATOR"] == "Education Unit Total"].set_index("NCESSCH")["STUDENT_COUNT"]
    m = m[m > 0]
    share = (num / m).dropna()
    if cap == "drop_above_1":  # switch ccd_share_cap: a share above 1 falls to the means of footnote 3
        return share[(share >= 0) & (share <= 1)]
    return share[share >= 0]


def impute_means(df, col, flag, on):
    """Footnote 3: mean among observed schools in the same LEA, then county, then the full frame. Flag marks imputed values."""
    if not on:  # missing-indicator method: blank set to 0, the flag column carries it
        df.loc[df[col].isna() & df["_eligible_" + col], col] = 0.0
        return df
    observed = df[df["_eligible_" + col] & df[col].notna()]  # means of observed schools only, fixed before any fill
    for key in ["leaid", "county_fips", None]:
        miss = df[col].isna() & df["_eligible_" + col]
        if not miss.any():
            break
        if key is None:
            df.loc[miss, col] = observed[col].mean()
        else:
            means = observed.groupby(key)[col].mean()
            df.loc[miss, col] = df.loc[miss, key].map(means)
    return df


def covariates(frame, lunch, memb, sw):
    df = frame.copy()
    if df["invite_id"].duplicated().any():
        stop("frame has duplicated invite_id")
    pub = df["frame_sector"].isin(["public", "charter"])
    df["frpl_share"] = df["nlsd_frpl_share"]
    fill = ccd_frpl(lunch, memb, sw["ccd_share_cap"])
    from_ccd = df["frpl_share"].isna() & pub & df["ncessch"].isin(fill.index)
    df.loc[from_ccd, "frpl_share"] = df.loc[from_ccd, "ncessch"].map(fill)
    df["frpl_from_ccd"] = from_ccd.astype(int)
    # observed flags before means imputation
    df["miss_frpl"] = (df["frpl_share"].isna() & pub).astype(int)
    df["miss_seda"] = (df["seda_achievement"].isna() & pub).astype(int)
    df["_eligible_frpl_share"] = pub
    df["_eligible_seda_achievement"] = pub
    df = impute_means(df, "frpl_share", "miss_frpl", sw["impute_means"])
    df = impute_means(df, "seda_achievement", "miss_seda", sw["impute_means"])
    if sw["income_fill"] == "log":  # switch income_fill: footnote 3 means taken over log income
        df["log_income"] = np.log(df["bg_median_income"] * 1000)
        df["miss_income"] = df["log_income"].isna().astype(int)
        df["_eligible_log_income"] = True
        df = impute_means(df, "log_income", "miss_income", sw["impute_means"])
    else:  # means taken over income in dollars, then the log
        df["miss_income"] = df["bg_median_income"].isna().astype(int)
        df["_eligible_bg_median_income"] = True
        df = impute_means(df, "bg_median_income", "miss_income", sw["impute_means"])
        inc = df["bg_median_income"].where(df["bg_median_income"] > 0)
        df["log_income"] = np.log(inc * 1000).fillna(0.0)
    for c in ["bg_poverty_rate", "bg_white_share", "bg_black_share", "bg_hispanic_share", "bg_asian_share"]:
        df["miss_" + c] = df[c].isna().astype(int)
        df["_eligible_" + c] = True
        df = impute_means(df, c, "miss_" + c, sw["impute_means"])
    df["bg_median_income"] = np.exp(df["log_income"]) / 1000
    df["private"] = (df["frame_sector"] == "private").astype(int)
    return df.drop(columns=[c for c in df.columns if c.startswith("_eligible_")])


# ---------------- S2 weights ----------------
def logit_fit(X, y, iters=50):
    b = np.zeros(X.shape[1])
    for _ in range(iters):
        p = 1 / (1 + np.exp(-(X @ b)))
        W = p * (1 - p)
        H = X.T @ (X * W[:, None])
        step = np.linalg.solve(H, X.T @ (y - p))
        b += step
        if np.max(np.abs(step)) < 1e-10:
            break
    return b


def weights(df, survey_ids, sw):
    d = df.copy()
    d["responded"] = d["invite_id"].isin(survey_ids).astype(int)
    d["income_term"] = d["log_income"] if sw["logit_income"] == "log" else d["bg_median_income"]
    d["frpl_share"] = np.where(d["private"] == 1, 0.0, d["frpl_share"])  # private: FRPL enters as 0, the indicator absorbs it
    Xdf = d[LOGIT_VARS].astype(float)
    if Xdf.isna().any().any():
        stop("missing value in a logit predictor; impute_means off leaves gaps the logit cannot take")
    mu, sd = Xdf.mean(), Xdf.std()
    X = np.column_stack([np.ones(len(d)), ((Xdf - mu) / sd).values])
    b = logit_fit(X, d["responded"].values.astype(float))
    p = 1 / (1 + np.exp(-(X @ b)))
    r = d["responded"].values == 1
    if sw["trim_on"] == "propensity":
        lo, hi = np.percentile(p[r], [1, 99])
        w = 1 / np.clip(p[r], lo, hi)
    else:
        w = 1 / p[r]
        lo, hi = np.percentile(w, [1, 99])
        w = np.clip(w, lo, hi)
    w = w * r.sum() / w.sum()
    out = d.loc[r, ["invite_id"]].copy()
    out["ipw"] = w
    out["pscore"] = p[r]
    return out, d


# ---------------- S3 pillars ----------------
def pillars(sv, items, sw):
    p = pd.DataFrame(index=sv.index)
    st = sv["policy_status"]
    written = st.isin([items["policy_status"]["district"], items["policy_status"]["school"]])
    ntop = sv[items["policy_topics"]].fillna(0).sum(axis=1)
    p["p_policy"] = np.where(st.isna(), np.nan, np.where(written, np.where(ntop >= items["policy_topics_min"], 2, 1), 0))
    p["p_student"] = np.where(sv["student_stance"].isna(), np.nan, (sv["student_stance"] == items["student_stance_encouraged"]).astype(float))
    p["p_teacher"] = sv[items["teacher_years"]].mean(axis=1, skipna=True)
    p["p_principal"] = sv[items["principal_tasks"]].fillna(0).eq(1).sum(axis=1) / len(items["principal_tasks"])
    p["p_future"] = np.where(sv["future_integration"].isna(), np.nan, sv["future_integration"].isin(items["future_top_codes"]).astype(float))
    p["p_tutor"] = np.where(sv["tutoring_license"].isna(), np.nan, (sv["tutoring_license"] == items["tutoring_yes"]).astype(float))
    pd_yes = sv["pd_by_june2025"]
    if sw["pd_pillar_top"] == "effective":
        top = sv["pd_effective"].isin(items["pd_effective_codes"])
    else:
        top = sv["pd_staff25_2h"] == items["pd_staff25_2h_yes"]
    p["p_pd"] = np.where(pd_yes.isna(), np.nan, np.where(pd_yes == 1, np.where(top, 2, 1), 0))
    return p


# ---------------- S4 index ----------------
def wmean_sd(x, w):
    m = np.isfinite(x)
    mu = np.sum(w[m] * x[m]) / np.sum(w[m])
    var = np.sum(w[m] * (x[m] - mu) ** 2) / np.sum(w[m])
    return mu, np.sqrt(var)


def index(P, w, base_mask, sw):
    Z = pd.DataFrame(index=P.index)
    for c in PILLARS:
        x = P[c].values.astype(float)
        mu, sd = wmean_sd(x[base_mask], w[base_mask])
        Z[c] = (x - mu) / sd
    any_present = Z.notna().any(axis=1)
    if sw["index_missing"] == "kling":
        avg = Z.fillna(0).sum(axis=1) / len(PILLARS)
    else:
        avg = Z.mean(axis=1, skipna=True)
    avg = avg.where(any_present)
    a = avg.values.astype(float)
    mu, sd = wmean_sd(a[base_mask], w[base_mask])
    return (a - mu) / sd, Z


# ---------------- S5 and S6 regressions ----------------
def wls_hc1(y, X, w):
    """Weighted least squares with HC1 robust standard errors (Stata's robust with pweights gives the same point estimates)."""
    sw_ = np.sqrt(w)
    Xw, yw = X * sw_[:, None], y * sw_
    XtX_inv = np.linalg.pinv(Xw.T @ Xw)
    b = XtX_inv @ (Xw.T @ yw)
    e = y - X @ b
    n = X.shape[0]
    k = np.linalg.matrix_rank(Xw)  # collinear columns (the three block-group missingness flags are identical) do not count, as in Stata
    meat = (X * (w * e)[:, None]).T @ (X * (w * e)[:, None])
    V = XtX_inv @ meat @ XtX_inv * n / (n - k)
    return b, np.sqrt(np.diag(V))


def design(d, cols, state_fe):
    X = [np.ones(len(d))]
    names = ["const"]
    for c in cols:
        v = d[c].values.astype(float)
        if np.nanstd(v) == 0:  # a constant missingness indicator is dropped
            continue
        X.append(v)
        names.append(c)
    if state_fe:
        st = sorted(d["state_fips"].unique())
        for s in st[1:]:
            X.append((d["state_fips"].values == s).astype(float))
            names.append(f"fe_{s}")
    return np.column_stack(X), names


def run_reg(d, ycol, focal, extra, state_fe, standardize, weighted_std):
    d = d.copy()
    w = d["ipw"].values
    if standardize:
        x = d[focal].values.astype(float)
        if weighted_std:
            mu, sd = wmean_sd(x, w)
        else:
            mu, sd = np.mean(x), np.std(x, ddof=1)
        d[focal] = (x - mu) / sd
    X, names = design(d, [focal] + extra, state_fe)
    b, se = wls_hc1(d[ycol].values.astype(float), X, w)
    j = names.index(focal)
    return b[j], se[j], len(d)


def check_keys(frame, survey):
    if frame["invite_id"].duplicated().any():
        stop("frame has duplicated invite_id")
    if survey["invite_id"].duplicated().any():
        stop("survey has a duplicated invite_id")
    bad = ~survey["invite_id"].isin(frame["invite_id"])
    if bad.any():
        stop(f"{bad.sum()} survey rows have an invite_id not in the frame (wrong merge key?)")


def analysis_frame(frame_cov, survey, wts, items, sw):
    check_keys(frame_cov, survey)
    sv = survey.copy()
    d = sv.merge(frame_cov, on="invite_id", how="left", validate="one_to_one").merge(wts, on="invite_id", how="left", validate="one_to_one")
    if d["ipw"].isna().any():
        stop("a respondent has no weight")
    if sw["sector_source"] == "survey":
        d["sector"] = d["school_type"]
    else:
        d["sector"] = d["frame_sector"]
    P = pillars(d, items, sw)
    d = pd.concat([d, P], axis=1)
    return d


def public_mask(d, sw):
    pub = d["sector"].isin(["public", "charter"])
    if sw["public_sample"] == "common_observed":
        return pub & (d["miss_frpl"] == 0) & (d["miss_seda"] == 0)
    if sw["public_sample"] == "seda_observed":
        return pub & (d["miss_seda"] == 0)
    if sw["public_sample"] == "nlsd_linked":
        return pub & (d["nlsd_linked"] == 1)
    return pub


def estimate(d, sw):
    w = d["ipw"].values
    rows = []
    pubm = public_mask(d, sw).values
    allm = d["sector"].isin(["public", "charter", "private"]).values
    if sw["index_std_base"] == "all_respondents":
        idx, _ = index(d[PILLARS], w, np.ones(len(d), bool), sw)
        d = d.assign(ai_index=idx)
    specs = [
        ("FRPL share", "frpl_share", "miss_frpl", pubm, 1, "Table C.1 col 1-2; Figure 3(d)"),
        ("SEDA achievement", "seda_achievement", "miss_seda", pubm, -1, "Table C.1 col 3-4; Figure 3(d)"),
        ("Log neighborhood median income, public sample", "log_income", "miss_income", pubm, -1, "Figure 3(d) (sample not stated)"),
        ("Log neighborhood median income, all schools", "log_income", "miss_income", allm, -1, "Table C.1 col 5-6; Figure 3(d)"),
    ]
    ctrl = CONTROL_RACE + ["miss_bg_black_share", "miss_bg_hispanic_share", "miss_bg_asian_share"]
    for label, focal, miss, mask, sign, place in specs:  # sign: +1 when a higher value means more disadvantage
        sub = d[mask].copy()
        if sw["index_std_base"] == "regression_sample":
            ii, _ = index(sub[PILLARS], sub["ipw"].values, np.ones(len(sub), bool), sw)
            sub["ai_index"] = ii
        sub = sub[np.isfinite(sub["ai_index"]) & sub[focal].notna()]
        for spec, extra, fe in [("baseline", [miss], False), ("controls", [miss] + ctrl, True)]:
            b, se, n = run_reg(sub, "ai_index", focal, extra, fe, False, False)
            rows.append(dict(measure=label, spec=spec, kind="unstandardized", coef=b, se=se, n=n, place=place))
            bs, ses, _ = run_reg(sub, "ai_index", focal, extra, fe, True, sw["measure_std_weighted"])
            # Figure 3(d) reads as one SD more disadvantage: higher SEDA or income is less disadvantage
            rows.append(dict(measure=label, spec=spec, kind="std_per_sd_disadvantage", coef=sign * bs,
                             se=ses, n=n, place=place))
    # S6 sector gaps
    trad_pub = d["sector"] == "public"
    sec_ctrl = ["log_income"] + CONTROL_RACE + ["miss_income", "miss_bg_black_share", "miss_bg_hispanic_share", "miss_bg_asian_share"]
    for label, mask, ind in [("charter", (trad_pub | (d["sector"] == "charter")).values, "charter"),
                             ("private", (trad_pub | (d["sector"] == "private")).values, "private_s")]:
        sub = d[mask].copy()
        sub["charter"] = (sub["sector"] == "charter").astype(float)
        sub["private_s"] = (sub["sector"] == "private").astype(float)
        if sw["index_std_base"] == "regression_sample":
            ii, _ = index(sub[PILLARS], sub["ipw"].values, np.ones(len(sub), bool), sw)
            sub["ai_index"] = ii
        sub = sub[np.isfinite(sub["ai_index"])]
        for spec, extra, fe in [("baseline", [], False), ("controls", sec_ctrl, True)]:
            b, se, n = run_reg(sub, "ai_index", ind, extra, fe, False, False)
            rows.append(dict(measure=f"{label} gap", spec=spec, kind="sector", coef=b, se=se, n=n, place="Table C.2; Figure 4"))
    return pd.DataFrame(rows), d
