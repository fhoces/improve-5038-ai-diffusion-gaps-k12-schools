"""Each non-default option of every switch in code/settings.json must change at least one estimate (the switch is live).
Usage: python3 test/switches.py <inputs folder> <out file>. Made-up inputs: the differences show the switch works, nothing more."""
import json, os, subprocess, sys, tempfile
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); CODE = os.path.join(os.path.dirname(HERE), "code")
INP, OUT = sys.argv[1], sys.argv[2]
def run(*sets):
    o = tempfile.mkdtemp(prefix="s5038_")
    a = [sys.executable, os.path.join(CODE, "run_all.py"), INP, "--out", o]
    for s in sets: a += ["--set", s]
    subprocess.run(a, capture_output=True, check=True)
    return pd.read_csv(os.path.join(o, "results.csv"))
# inert on the made-up files for a known reason, and tested elsewhere (second check, 29 December 2026)
INERT = {"ccd_share_cap=keep": "the made-up CCD files hold no share above 1; test T9 of test_chain.py checks it on a toy file"}
base = run()
sw = json.load(open(os.path.join(CODE, "settings.json")))["switches"]
rows, dead = [], []
for k, v in sw.items():
    for opt in v["options"]:
        if opt == v["value"]: continue
        r = run(f"{k}={opt}")
        diff = (r.coef - base.coef).abs().max(); dn = (r.n != base.n).sum()
        rows.append(dict(switch=k, option=opt, max_abs_change_in_any_coefficient=round(diff, 6), estimates_with_other_n=int(dn)))
        if diff < 1e-12 and dn == 0 and f"{k}={opt}" not in INERT: dead.append(f"{k}={opt}")
pd.DataFrame(rows).to_csv(OUT, sep="\t", index=False)
print(pd.DataFrame(rows).to_string(index=False))
print("dead switches:", dead or "none"); sys.exit(1 if dead else 0)
