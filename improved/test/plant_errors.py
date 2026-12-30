"""T6 of log/frozen.txt: plant one error at a time in a copy of code/ and check that test_chain.py fails.
Usage: python3 test/plant_errors.py <inputs folder>. Exit 0 when every planted error is caught."""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
CODE = os.path.join(os.path.dirname(HERE), "code")
INP = os.path.abspath(sys.argv[1])

PLANTS = [
    ("wrong filter: private schools kept in the FRPL and SEDA sample",
     'pub = d["sector"].isin(["public", "charter"])\n    if sw["public_sample"]',
     'pub = d["sector"].isin(["public", "charter", "private"])\n    if sw["public_sample"]'),
    ("wrong weight: p in place of 1/p", "w = 1 / p[r]", "w = p[r]"),
    ("no trimming of the weights", "w = np.clip(w, lo, hi)", "w = w"),
    ("wrong merge key: CCD lunch counts grouped by district id", 'num = l.groupby("NCESSCH")', 'num = l.groupby("LEAID")'),
    ("wrong filter: CCD membership rows not limited to the school total",
     'm = memb[memb["TOTAL_INDICATOR"] == "Education Unit Total"]', 'm = memb[memb["TOTAL_INDICATOR"] != ""]'),
    ("wrong aggregation: index averages raw pillars, not standardized ones", "Z[c] = (x - mu) / sd", "Z[c] = x"),
    ("wrong aggregation: missing pillars averaged over the available ones under the Kling switch",
     "avg = Z.fillna(0).sum(axis=1) / len(PILLARS)", "avg = Z.mean(axis=1, skipna=True)"),
    ("PD switch ignored", 'if sw["pd_pillar_top"] == "effective":', "if True:"),
    ("unweighted regression", "sw_ = np.sqrt(w)", "sw_ = np.sqrt(np.ones_like(w))"),
    ("policy pillar threshold of 2 topics", 'ntop >= items["policy_topics_min"]', "ntop >= 2"),
    ("imputation from already-imputed means (the error found during the build)",
     'means = observed.groupby(key)[col].mean()', 'means = df[df["_eligible_" + col]].groupby(key)[col].mean()'),
    # planted by the second check (29 December 2026); the first five passed every test before test T8 was added
    ("wrong filter: private-gap sample keeps charter schools",
     '("private", (trad_pub | (d["sector"] == "private")).values, "private_s")',
     '("private", (trad_pub | (d["sector"] == "private") | (d["sector"] == "charter")).values, "private_s")'),
    ("wrong merge key: state fixed effects keyed on county",
     'st = sorted(d["state_fips"].unique())\n        for s in st[1:]:\n            X.append((d["state_fips"].values == s)',
     'st = sorted(d["county_fips"].unique())\n        for s in st[1:]:\n            X.append((d["county_fips"].values == s)'),
    ("wrong sign: charter indicator coded on traditional public schools",
     'sub["charter"] = (sub["sector"] == "charter").astype(float)', 'sub["charter"] = (sub["sector"] == "public").astype(float)'),
    ("wrong weight: controls regressions unweighted",
     '    X, names = design(d, [focal] + extra, state_fe)\n',
     '    X, names = design(d, [focal] + extra, state_fe)\n    w = np.ones_like(w) if state_fe else w\n'),
    ("wrong aggregation: sector controls drop log income (Table C.2)",
     'sec_ctrl = ["log_income"] + CONTROL_RACE', 'sec_ctrl = CONTROL_RACE'),
    ("wrong filter: rows with imputed block group shares dropped in silence",
     'sub = sub[np.isfinite(sub["ai_index"]) & sub[focal].notna()]',
     'sub = sub[np.isfinite(sub["ai_index"]) & sub[focal].notna() & (sub["miss_bg_black_share"] == 0)]'),
    ("wrong weight: trimming at the 5th and 95th percentiles", "lo, hi = np.percentile(w, [1, 99])", "lo, hi = np.percentile(w, [5, 95])"),
    ("wrong degrees of freedom: collinear columns counted in the HC1 correction",
     "k = np.linalg.matrix_rank(Xw)", "k = X.shape[1]"),
]

missed = []
for name, old, new in PLANTS:
    tmp = tempfile.mkdtemp(prefix="p5038_")
    shutil.copytree(CODE, os.path.join(tmp, "code"))
    f = os.path.join(tmp, "code", "pipeline.py")
    s = open(f).read()
    if s.count(old) != 1:
        print(f"NOT PLANTED (text not found once): {name}")
        missed.append(name)
        shutil.rmtree(tmp)
        continue
    open(f, "w").write(s.replace(old, new))
    p = subprocess.run([sys.executable, os.path.join(HERE, "test_chain.py"), INP, os.path.join(tmp, "code")],
                       capture_output=True, text=True)
    nfail = sum(1 for line in p.stdout.splitlines() if line.startswith("FAIL"))
    caught = p.returncode != 0
    print(f"{'CAUGHT' if caught else 'MISSED'}  {name}  ({nfail} tests failed)")
    if not caught:
        missed.append(name)
    shutil.rmtree(tmp)
print(f"\n{len(PLANTS) - len(missed)} of {len(PLANTS)} planted errors caught")
sys.exit(1 if missed else 0)
