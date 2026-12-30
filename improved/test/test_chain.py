"""Tests T1 to T5 of log/frozen.txt. Usage: python3 test/test_chain.py <inputs folder> [<code folder>]
Exit 0 when every test passes, 1 otherwise. Runs code/run_all.py as a separate process for each switch it tests."""
import os
import shutil
import subprocess
import sys
import tempfile

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import indep  # noqa: E402

INP = os.path.abspath(sys.argv[1])
CODE = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else os.path.join(os.path.dirname(HERE), "code")
sys.path.insert(0, CODE)
import pipeline as P  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail else ""))
    if not ok:
        fails.append(name)


def run(inputs, *sets):
    out = tempfile.mkdtemp(prefix="o5038_")
    args = [sys.executable, os.path.join(CODE, "run_all.py"), inputs, "--out", out]
    for s in sets:
        args += ["--set", s]
    p = subprocess.run(args, capture_output=True, text=True)
    res = pd.read_csv(os.path.join(out, "results.csv")) if os.path.exists(os.path.join(out, "results.csv")) else None
    shutil.rmtree(out)
    return p.returncode, res, p.stderr


def get(res, measure, kind, spec="baseline"):
    r = res[(res.measure == measure) & (res.kind == kind) & (res.spec == spec)].iloc[0]
    return r.coef, r.se, int(r.n)


# T4 pillar coding on hand-made rows
items = P.load_settings(os.path.join(CODE, "settings.json"))[0]["items"]
rows = pd.DataFrame({
    "policy_status": [0, 1, 2, 3, 3, np.nan],
    "pol_topic_privacy": [np.nan, np.nan, 1, 1, 1, np.nan], "pol_topic_honesty": [np.nan, np.nan, 1, 1, 0, np.nan],
    "pol_topic_sped": [np.nan, np.nan, 0, 1, 0, np.nan], "pol_topic_access": [np.nan, np.nan, 0, 0, 0, np.nan],
    "pol_topic_filter": [np.nan, np.nan, 0, 0, np.nan, np.nan],
    "student_stance": [1, 2, 3, 1, np.nan, 1],
    "teach_use_2022": [0, 0, 1, np.nan, 0, 0], "teach_use_2023": [0, 1, 1, np.nan, 0, 0],
    "teach_use_2024": [1, 1, 1, np.nan, 0, 1], "teach_use_2025": [1, 1, 1, np.nan, 1, 1],
    "pr_use_admin": [1, np.nan, 1, np.nan, 1, 1], "pr_use_data": [np.nan, np.nan, 1, np.nan, 1, np.nan],
    "pr_use_pd": [np.nan, np.nan, 1, np.nan, np.nan, np.nan], "pr_use_meetings": [1, np.nan, 1, np.nan, np.nan, np.nan],
    "future_integration": [5, 4, 3, 1, np.nan, 2], "tutoring_license": [1, 2, 3, np.nan, 1, 2],
    "pd_by_june2025": [0, 1, 1, 1, np.nan, 1], "pd_effective": [np.nan, 5, 2, 4, np.nan, 1],
    "pd_staff25_2h": [np.nan, 0, 1, 1, np.nan, 1],
})
pe = P.pillars(rows, items, {"pd_pillar_top": "effective"})
ps = P.pillars(rows, items, {"pd_pillar_top": "staff25_2h"})
exp = {
    "p_policy": [0, 0, 1, 2, 1, np.nan], "p_student": [1, 0, 0, 1, np.nan, 1],
    "p_teacher": [0.5, 0.75, 1, np.nan, 0.25, 0.5], "p_principal": [0.5, 0, 1, 0, 0.5, 0.25],
    "p_future": [1, 1, 0, 0, np.nan, 0], "p_tutor": [1, 0, 0, np.nan, 1, 0],
}
for c, v in exp.items():
    check(f"T4 pillar {c} on hand rows", np.allclose(pe[c].values.astype(float), v, equal_nan=True), f"{list(pe[c])} vs {v}")
check("T4 PD pillar, top code 'effective' (Appendix A.1)", np.allclose(pe.p_pd.values.astype(float), [0, 2, 1, 2, np.nan, 1], equal_nan=True),
      str(list(pe.p_pd)))
check("T4 PD pillar, top code 'staff25_2h' (Figure C.1 notes)", np.allclose(ps.p_pd.values.astype(float), [0, 1, 2, 2, np.nan, 2], equal_nan=True),
      str(list(ps.p_pd)))

# T1 merge key: a survey id not in the frame, and a duplicated frame id, must stop the run
tmp = tempfile.mkdtemp(prefix="t5038_")
for f in os.listdir(INP):
    os.symlink(os.path.join(INP, f), os.path.join(tmp, f))
sv = pd.read_csv(os.path.join(INP, "survey.csv"), dtype={"invite_id": str})
os.remove(os.path.join(tmp, "survey.csv"))
bad = sv.copy()
bad["invite_id"] = bad["ResponseId"]
bad.to_csv(os.path.join(tmp, "survey.csv"), index=False)
code, _, err = run(tmp)
check("T1 survey keyed on a wrong column stops the run", code == 2 and "not in the frame" in err, err.strip()[-80:])
os.remove(os.path.join(tmp, "survey.csv"))
os.symlink(os.path.join(INP, "survey.csv"), os.path.join(tmp, "survey.csv"))
fr = pd.read_csv(os.path.join(INP, "frame.csv"), dtype=str, keep_default_na=False)
os.remove(os.path.join(tmp, "frame.csv"))
pd.concat([fr, fr.iloc[:1]]).to_csv(os.path.join(tmp, "frame.csv"), index=False)
code, _, err = run(tmp)
check("T1 duplicated frame id stops the run", code == 2 and "duplicated" in err, err.strip()[-80:])
os.remove(os.path.join(tmp, "survey.csv"))
code, _, err = run(tmp)
check("T1 a missing input stops the run with its name", code == 2 and "survey.csv" in err, err.strip()[-80:])
shutil.rmtree(tmp)
merged = sv.merge(fr, on="invite_id", how="left")
agree = (merged.school_type == merged.frame_sector)[merged.school_type != "other"].mean()
check("T1 frame sector agrees with reported type for the merged rows", agree > 0.95, f"{agree:.3f}")

# Default run: internal checks (T2 weights, T3 filter) and comparison with the independent version (T5)
code, res, err = run(INP)
check("T2/T3 run_all internal checks pass (weights sum, Table A.2 balance, public sample filter, index scale)", code == 0, err[-200:])
for sw_pd in ["effective", "staff25_2h"]:
    for sw_s in ["common_observed", "all_public"]:
        c, res, err = run(INP, f"pd_pillar_top={sw_pd}", f"public_sample={sw_s}")
        ind = indep.main_slopes(INP, pd_top=sw_pd, public_sample=sw_s)
        for m, sign in [("FRPL share", 1), ("SEDA achievement", -1), ("Log neighborhood median income, all schools", -1)]:
            b, se, n = get(res, m, "std_per_sd_disadvantage")
            ib, ise, inn = ind[m]
            ok = abs(b - sign * ib) < 1e-6 and abs(se - ise) < 1e-6 and n == inn
            check(f"T5 {m} standardized slope agrees with the independent version ({sw_pd}, {sw_s})", ok,
                  f"ours {b:.8f} ({se:.6f}) n={n}; indep {sign*ib:.8f} ({ise:.6f}) n={inn}")
        b, se, n = get(res, "FRPL share", "unstandardized")
        ib, ise, inn = ind["FRPL share raw"]
        check(f"T5 FRPL unstandardized slope agrees ({sw_pd}, {sw_s})", abs(b - ib) < 1e-6 and n == inn, f"{b:.8f} vs {ib:.8f}")

# T3 independent count of the public sample from the raw files, default switch
d, pubs = indep.build(INP)
_, res, _ = run(INP)
check("T3 FRPL sample size equals an independent count from the raw files", get(res, "FRPL share", "unstandardized")[2] == int(pubs.sum()),
      f"{get(res, 'FRPL share', 'unstandardized')[2]} vs {int(pubs.sum())}")
n_all = int(d.school_type.isin(["public", "charter", "private"]).sum())
check("T3 income sample: public, charter and private only", get(res, "Log neighborhood median income, all schools", "unstandardized")[2] == n_all,
      f"vs {n_all}")

# T8 (second check, 29 December 2026): controls columns of Table C.1 and the sector gaps of Table C.2 against an
# independent version (test/indep_controls.py). Before this test, a wrong sample, sign, weight, fixed-effect key or
# control in these regressions passed every test.
import indep_controls  # noqa: E402
ic = indep_controls.controls_and_sector(INP)
for m, sign in [("FRPL share", 1), ("SEDA achievement", -1), ("Log neighborhood median income, all schools", -1)]:
    for kind, key, sg in [("unstandardized", "unstandardized", 1), ("std_per_sd_disadvantage", "std", sign)]:
        b, se, n = get(res, m, kind, "controls")
        ib, ise, inn = ic[(m, key)]
        check(f"T8 {m}, controls, {kind} agrees with the independent version",
              abs(b - sg * ib) < 1e-6 and abs(se - ise) < 1e-6 and n == inn,
              f"ours {b:.8f} ({se:.6f}) n={n}; indep {sg*ib:.8f} ({ise:.6f}) n={inn}")
for m in ["charter gap", "private gap"]:
    for spec in ["baseline", "controls"]:
        b, se, n = get(res, m, "sector", spec)
        ib, ise, inn = ic[(m, spec)]
        check(f"T8 {m}, {spec}, agrees with the independent version",
              abs(b - ib) < 1e-6 and abs(se - ise) < 1e-6 and n == inn,
              f"ours {b:.8f} ({se:.6f}) n={n}; indep {ib:.8f} ({ise:.6f}) n={inn}")
d_all, _ = indep.build(INP)
for m, typ in [("charter gap", ["public", "charter"]), ("private gap", ["public", "private"])]:
    nn = int(d_all.school_type.isin(typ).sum())
    check(f"T8 {m} sample: {' and '.join(typ)} schools only", get(res, m, "sector")[2] == nn, f"vs {nn}")

# T9 (second check): the CCD reader on a toy file; a share above 1 is dropped under the default and kept under "keep";
# a blank count (the real files leave suppressed counts blank) or a negative code leaves the school out
toy_l = pd.DataFrame({"NCESSCH": ["010000000001"] * 2 + ["010000000002"] * 2 + ["010000000003"] * 2 + ["010000000004"] * 2,
                      "DATA_GROUP": "Free and Reduced-price Lunch Table",
                      "LUNCH_PROGRAM": ["Free lunch qualified", "Reduced-price lunch qualified"] * 4,
                      "STUDENT_COUNT": [60, 20, 100, 30, np.nan, 5, -1, 5]})
toy_m = pd.DataFrame({"NCESSCH": ["010000000001", "010000000002", "010000000003", "010000000004"],
                      "TOTAL_INDICATOR": "Education Unit Total", "STUDENT_COUNT": [100, 100, 100, 100]})
a, b = P.ccd_frpl(toy_l, toy_m), P.ccd_frpl(toy_l, toy_m, "keep")
check("T9 CCD reader: share above 1 dropped by default, kept under keep, blank or negative counts left out",
      list(a.index) == ["010000000001"] and abs(a.iloc[0] - 0.8) < 1e-12 and sorted(b.index) == ["010000000001", "010000000002"],
      f"{a.to_dict()} / {b.to_dict()}")

print(f"\n{len(fails)} failed" if fails else "\nall tests passed")
sys.exit(1 if fails else 0)
