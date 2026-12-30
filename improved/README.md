# AI Diffusion Gaps (Campos and Singleton, 2026): code written from the paper

The authors published no code and no data; the survey answers are theirs and private. This folder holds code written from the paper for the
chain from an invitation frame and a principal survey to the disadvantage gap and the sector gaps, with every choice the paper leaves open as a
named switch in `code/settings.json`. The full account is in [../IMPROVEMENT-REPORT.md](../IMPROVEMENT-REPORT.md).

- `code/run_all.py`: one command for the whole chain; `code/pipeline.py`: steps 1 to 6; `code/make_fake.py`: the made-up inputs.
- `test/`: two independent versions, the tests, the planted errors, the switch check, the printed targets (`targets.tsv`, never used by `code/`).
- `out/`: runs on made-up data only; the numbers mean nothing about schools.
- `inputs/`: `SOURCES.tsv` only. Make the made-up files with `python3 code/make_fake.py inputs/fake` (seed 5038; the checksums in
  `SOURCES.tsv` must match).
