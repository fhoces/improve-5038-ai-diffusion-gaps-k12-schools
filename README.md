# Improvement of "AI Diffusion Gaps: Unequal Integration of AI Across K-12 Schools" (Campos and Singleton)

NBER Working Paper 35347, June 2026, https://doi.org/10.3386/w35347.

**What was improved, and how it was checked: see the report, [IMPROVEMENT-REPORT.md](IMPROVEMENT-REPORT.md).**

This repository holds one improvement made by the census of quantitative analyses of AI and the US economy: Python code, written from the paper
by the census project, for every step behind the disadvantage gap (Table C.1 and Figure 3 panel (d)) and the sector gaps (Table C.2), tested on
made-up files. Everything is in `improved/`. It holds none of the authors' materials and no input data. The code has never been run on the
authors' data.

## Where to get the original materials

- **The paper**: https://doi.org/10.3386/w35347. The authors published no code and no data for it. Section 2 of the report lists the places searched.
- **The principal survey** (1,254 retained respondents, December 2025 to February 2026): private, held by the authors. The questionnaire is not
  published; Table A.1 of the paper summarizes it.
- **The invitation frame**: built by the authors from the NCES Common Core of Data and Private School Survey universes (public): https://nces.ed.gov/ccd/files.asp and https://nces.ed.gov/surveys/pss/.
- **CCD lunch and membership files, 2023-24** (public): https://nces.ed.gov/ccd/Data/zip/ccd_sch_033_2324_l_1a_073124.zip and
  https://nces.ed.gov/ccd/Data/zip/ccd_sch_052_2324_l_1a_073124.zip (about 207 MB zipped).
- **National Longitudinal School Database** (Carroll et al., 2023), **Stanford Education Data Archive**, and **Census block group** covariates: public
  sources named in section 3 of the paper; the authors' linked file is not published.

## Running

Python 3 with numpy and pandas; the tests also need statsmodels. From `improved/`:

    python3 code/make_fake.py inputs/fake           # made-up files, seed 5038 (about 50 MB, not in the repository)
    python3 code/run_all.py inputs/fake --out out    # the chain; --set switch=value for an option
    python3 test/test_chain.py inputs/fake           # 44 tests
    python3 test/plant_errors.py inputs/fake         # 19 planted errors, each must make a test fail (a few minutes)

`out/` holds runs on made-up data only. Its numbers say nothing about schools. With the real data, the four files go in one folder with the column
names of `code/make_fake.py`, and the answer codes in `code/settings.json` are set to the questionnaire's.
