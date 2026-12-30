"""Second check (29 December 2026): an independent version of the controls columns of Table C.1 and of the sector
gaps of Table C.2 (S5 controls and S6 of log/frozen.txt), with statsmodels. Steps S1 to S4 come from test/indep.py,
which is written apart from code/. Default switches only.
Controls: block group Black, Hispanic and Asian shares, their missingness flags, state fixed effects; the sector
regressions add log income and its flag (Table C.2 prints a row for log income in its controls columns)."""
import numpy as np
import pandas as pd
import statsmodels.api as sm

import indep


def _fit(s, cols, focal, state_fe):
    X = s[cols].astype(float)
    X = X.loc[:, X.nunique() > 1]
    if state_fe:
        X = X.join(pd.get_dummies(s.state_fips.astype(str), prefix="st", drop_first=True).astype(float))
    X = sm.add_constant(X, has_constant="add")
    r = sm.WLS(s.idx, X, weights=s.w).fit(cov_type="HC1")
    return r.params[focal], r.bse[focal], len(s)


RACE = ["bg_black_share", "bg_hispanic_share", "bg_asian_share"]
RACE_M = ["m_" + c for c in RACE]


def controls_and_sector(folder):
    d, pubs = indep.build(folder)
    d = d[d.idx.notna()].copy()
    pubs = pubs.loc[d.index]
    out = {}
    allm = d.sector.isin(["public", "charter", "private"])
    for name, rows, x, m in [("FRPL share", pubs, "frpl", "mf"), ("SEDA achievement", pubs, "seda_achievement", "ms"),
                             ("Log neighborhood median income, all schools", allm, "linc", "mi")]:
        s = d[rows].copy()
        out[(name, "unstandardized")] = _fit(s, [x, m] + RACE + RACE_M, x, True)
        v = s[x]
        mu = np.average(v, weights=s.w)
        s[x] = (v - mu) / np.sqrt(np.average((v - mu) ** 2, weights=s.w))
        out[(name, "std")] = _fit(s, [x, m] + RACE + RACE_M, x, True)
    d["is_charter"] = (d.sector == "charter").astype(float)
    d["is_private"] = (d.sector == "private").astype(float)
    sec = ["linc", "mi"] + RACE + RACE_M
    for name, rows, x in [("charter gap", d.sector.isin(["public", "charter"]), "is_charter"),
                          ("private gap", d.sector.isin(["public", "private"]), "is_private")]:
        s = d[rows]
        out[(name, "baseline")] = _fit(s, [x], x, False)
        out[(name, "controls")] = _fit(s, [x] + sec, x, True)
    return out
