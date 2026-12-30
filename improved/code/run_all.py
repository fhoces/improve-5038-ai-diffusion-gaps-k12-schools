"""One command for the whole chain: python3 code/run_all.py <inputs folder> [--out <folder>] [--set switch=value ...]

Inputs: frame.csv, survey.csv, ccd_lunch.csv, ccd_membership.csv (see README). Outputs in --out (default out/):
results.csv (every estimate), choices.tsv (every switch with its place in the paper), checks.txt (internal checks, passed or failed).
"""
import argparse
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pipeline as P  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("inputs")
    ap.add_argument("--out", default="out")
    ap.add_argument("--settings", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "settings.json"))
    ap.add_argument("--set", action="append", default=[], help="switch=value")
    a = ap.parse_args(argv)
    if not os.path.isdir(a.inputs):
        P.stop(f"inputs folder not found: {a.inputs}")
    over = dict(kv.split("=", 1) for kv in a.set)
    settings, sw = P.load_settings(a.settings, over)
    os.makedirs(a.out, exist_ok=True)

    frame, survey, lunch, memb = P.read_inputs(a.inputs)
    P.check_keys(frame, survey)
    cov = P.covariates(frame, lunch, memb, sw)
    wts, dlog = P.weights(cov, set(survey["invite_id"]), sw)
    d = P.analysis_frame(cov, survey, wts, settings["items"], sw)
    res, d = P.estimate(d, sw)
    res.to_csv(os.path.join(a.out, "results.csv"), index=False, float_format="%.12g")

    with open(os.path.join(a.out, "choices.tsv"), "w") as f:
        f.write("switch\tvalue\toptions\tplace in the paper\twhy this default\n")
        for k, v in settings["switches"].items():
            f.write(f"{k}\t{sw[k]}\t{'/'.join(map(str, v['options']))}\t{v['place']}\t{v['why']}\n")

    checks = []

    def chk(name, ok, detail):
        checks.append(f"{'PASSED' if ok else 'FAILED'}\t{name}\t{detail}")

    chk("weights sum to the number of respondents", abs(d["ipw"].sum() - len(d)) < 1e-6, f"{d['ipw'].sum():.6f} vs {len(d)}")
    r = dlog["responded"] == 1
    for v in ["frpl_share", "bg_poverty_rate", "income_term", "bg_white_share", "bg_black_share", "bg_asian_share", "private"]:
        fm = dlog[v].mean()
        raw = dlog.loc[r, v].mean()
        wm = np.average(dlog.loc[r, v].values, weights=d.set_index("invite_id").loc[dlog.loc[r, "invite_id"], "ipw"].values)
        chk(f"Table A.2 balance, {v}: IPW respondent mean closer to the frame mean than the raw mean",
            abs(wm - fm) <= abs(raw - fm) + 1e-12, f"frame {fm:.4f} raw {raw:.4f} ipw {wm:.4f}")
    pm = P.public_mask(d, sw)
    chk("public sample holds no private or other-type school", not d.loc[pm, "sector"].isin(["private", "other"]).any(),
        f"sectors {sorted(d.loc[pm, 'sector'].unique())}")
    w = d["ipw"].values
    if sw["index_std_base"] == "all_respondents":
        mu, sd = P.wmean_sd(d["ai_index"].values, w)
        chk("index has IPW mean 0 and SD 1 over all respondents", abs(mu) < 1e-9 and abs(sd - 1) < 1e-9, f"mean {mu:.2e} sd {sd:.9f}")
    n_counts = d["sector"].value_counts().to_dict()
    chk("respondent counts by sector (section 3 sizes are a shape of the made-up files, not a target)", True, str(n_counts))
    with open(os.path.join(a.out, "checks.txt"), "w") as f:
        f.write("Internal checks of the chain (made-up inputs: the numbers below mean nothing about schools)\n")
        f.write("\n".join(checks) + "\n")
    print(res.to_string(index=False))
    print("\n".join(checks))
    if any(c.startswith("FAILED") for c in checks):
        sys.exit(1)


if __name__ == "__main__":
    main()
