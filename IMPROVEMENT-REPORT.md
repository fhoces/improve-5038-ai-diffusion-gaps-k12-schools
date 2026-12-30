# Improvement report: AI diffusion gaps across K-12 schools

| | |
|---|---|
| Study | AI Diffusion Gaps: Unequal Integration of AI Across K-12 Schools |
| Authors | Christopher Campos and John D. Singleton, 2026 |
| Version used | NBER Working Paper 35347, June 2026, https://doi.org/10.3386/w35347 |
| Census score before | 2 of 6: method described in detail (the authors' own survey of 1,254 school principals, merged with named public school files, a seven-part index with its coding, response weights from a stated model, weighted regressions); no code or data published |
| Census score after | 3 of 6: code written from the paper for the whole chain to the main number, tested on made-up files; mark "our code, never run on the authors' data" |
| Date | 29 December 2026 |
| Done by | Claude Opus, under the census project's improvement protocol |
| Cost | 6.95 dollars at API list prices: 3.06 for the searches, the code and its checks and 3.89 for the second check and this repository |

## 1. Summary
The authors published no code and no data, and their survey answers are private. This repository adds code, written from the paper, that runs the whole chain from a principal survey file and an invitation frame of schools to the disadvantage gap and the sector gaps, with every choice the paper leaves open as a named switch. It ran only on made-up files shaped as the paper describes its data, so it shows that the method can be written down and run, not that the authors' numbers hold.

## 2. What the authors published
The paper and its online appendix. Searched again on 29 December 2026: the GitHub search by title and topic (nothing), the first author's GitHub account (two repositories, neither on this paper), the first author's research page (the paper, listed as under review, with a brief and a podcast, no code or data), a DataCite search (nothing). Earlier searches by the census project (25 and 26 December 2026) found no package on Zenodo, Hugging Face, openICPSR, OSF or the registry of trials of the American Economic Association. The paper has no data availability statement.

## 3. What was improved
**The chain to the main number** (`code/`). One command reads four input files and runs six steps. Step 1 builds school covariates: free and reduced-price lunch (FRPL) share from the National Longitudinal School Database when a school is linked, else from Common Core of Data (CCD) lunch and membership counts, else means of observed schools in the same district, county or the whole frame (footnote 3). Step 2 fits the response model of footnote 4 and the notes of Table A.2 on the whole invitation frame (seven predictors), and turns it into inverse-propensity weights, trimmed at the 1st and 99th percentiles and scaled to sum to the number of respondents. Step 3 codes the seven pillars of Appendix A.1. Step 4 builds the index as in Kling, Liebman and Katz (2007): weighted standardization of each pillar, average, weighted re-standardization. Step 5 runs the weighted regressions of Table C.1 and Figure 3 panel (d), baseline and with controls, with robust standard errors of the HC1 kind. Step 6 runs the sector regressions of Table C.2 and Figure 4.

**Switches** (`code/settings.json`, written out with each run as `out/choices.tsv`). Eleven choices (two of them listed by the second check), each with its place in the paper and the reason for its default. Two of them are the gaps named by the census score: the top code of the professional development pillar, and the sample of the FRPL and SEDA regressions.

**Made-up inputs** (`code/make_fake.py`). A frame of 73,239 schools, CCD-shaped long files, and 1,254 survey rows (998 traditional public, 87 charter, 143 private, 26 other, as in section 3), with blanks where the paper says data are missing. Their coefficients are ours and mean nothing.

**Tests** (`test/`). A second implementation of steps 1 to 5, written apart with another library, must agree with the main code to 1e-6 on four slopes, under both options of the professional development switch and two of the three options of the sample switch. Hand-made rows test the pillar coding. Wrong keys and missing files must stop the run. Since the second check, a further independent version (`test/indep_controls.py`) must agree on the columns with controls of Table C.1 and on the four sector regressions of Table C.2, with their sample sizes, and a toy file tests the CCD reader.

## 4. How it was checked
- `test/test_chain.py`: 44 tests, all passed (`out/tests.txt`). During the build the second implementation found one error of ours: the county and frame means used to fill missing covariates were first computed over values already filled at the district step. The paper says means of observed schools; the code was corrected before any second check.
- `test/plant_errors.py`: nineteen planted errors. Eleven are the builder's (a wrong sample filter, weights of p in place of 1/p, no trimming, a wrong merge key for the CCD counts, a wrong CCD row filter, two wrong aggregations of the index, the professional development switch ignored, an unweighted regression, a wrong policy threshold, and the error found during the build). Eight were added by the second check: charter schools kept in the private-gap sample, state fixed effects keyed on the county, the charter indicator coded on the wrong schools, unweighted regressions with controls, log income left out of the sector controls, rows dropped in silence, trimming at the 5th and 95th percentiles, and a wrong count of columns in the robust standard errors. All nineteen make the tests fail (`out/plant_errors.txt`); the first five of the checker's passed every test before the independent version of the controls and sector regressions was added.
- `test/switches.py`: every option of every switch changes at least one estimate (`out/switch_effects.tsv`), except the CCD share cap, which cannot act on the made-up files (they hold no share above 1) and is tested on a toy file.
- Second check (29 December 2026), by a new agent: its own version of steps 1 to 6, written from the frozen note and the paper before it opened this code, agreed with this code to 1e-10 on every estimate once two differences were settled. (1) Error, fixed: the robust standard errors counted collinear columns (the three missingness flags of the block group shares are identical) in the small-sample correction; Stata counts only the columns it keeps. The standard errors of the columns with controls fell by about 0.1 percent; no coefficient moved. (2) A choice the build had not listed: missing income was filled with means of log income. It is now the switch `income_fill` (default unchanged; the other option takes means of income in dollars).
- A run from a clean copy in a new folder, with the made-up files made again from the seed, gave identical inputs and identical outputs.
- Not done: no comparison with the printed numbers is possible. They are listed in `test/targets.tsv` for a run on the real data.

## 5. What it does not do
It does not reproduce any number of the paper. It never saw the survey answers, the questionnaire, the invitation frame, or the linked school files. The item names and answer codes of the survey are ours, because the questionnaire is not published (Table A.1 only summarizes it). The CCD-shaped files follow the layout of the CCD long files. The second check ran the CCD reader on the real 2023-24 CCD lunch file and on the first 512 kilobytes of the real 2023-24 membership file (the whole file is about 207 MB zipped and was not fetched): the column names and category labels the code uses are those of the real files, school ids keep their leading zeros, and for 79,656 of 79,687 schools the free plus reduced-price count read by the code equals the file's own total row. In the real files a suppressed count is blank, not negative; the code leaves out both. The selection-corrected estimates, the incentive-group splits, the mechanism regressions of section 7 and the cell-phone policy data are not built.

## 6. Choices the paper does not state
Defaults first; all in `out/choices.tsv`.
- Professional development pillar, top code: Appendix A.1 gives the top point for training received and perceived as effective; the notes of Figures C.1, C.2, C.4 and C.5 give it when at least a quarter of instructional staff completed two or more hours. Default: Appendix A.1, which section 6.1 names as the full coding rules.
- Sample of the FRPL and SEDA regressions: Table C.1 uses 932 of the 1,085 public and charter schools and does not say why. Default: schools whose FRPL share and SEDA score are both observed, because both columns share one N and the notes of Figure C.5 speak of a common public-school sample. Options: all 1,085 with imputed values flagged; schools linked to the National Longitudinal School Database; schools whose SEDA score is observed (added by the second check). The default sits uneasily with the notes of Figure E.1, where the FRPL estimate in the common public-school sample controls for FRPL missingness: under the default every FRPL share in the sample is observed, so that control has nothing to do. All four readings remain guesses. In the same way, the private columns of Table C.2 use 1,129 schools, twelve fewer than the 998 traditional public and 143 private schools of section 3; no stated rule gives that number, and the code keeps all of them.
- Income in the response model: in logs (notes of Table A.2) or in levels (footnote 4). Default: logs.
- Trimming: of the weights (default) or of the propensities.
- Missing pillars: set to the mean and divided by seven, as in Kling et al. (default), or the mean of the available pillars.
- Standardization of the disadvantage measure: weighted (default) or not; standardization of pillars and index over all respondents (default) or the regression sample.
- School type: as reported in the survey (default) or from the frame.
- Missing covariates: filled by means as in footnote 3 (default), or set to 0 with a missing flag.
- Missing income: means taken over log income (default), or over income in dollars and then the log (listed by the second check).
- CCD shares: a free and reduced-price share above 1 is dropped and the school falls to the means (default), or kept (listed by the second check).
- Fixed, not switched: the sector regressions with controls include log neighborhood income, as the notes of Figure 4 say (the notes of Table C.2 do not list it, while the table prints a row for it). The 26 schools of other type are left out of the all-schools income regression (1,085 plus 143 gives the printed 1,228).

## 7. How to get the data
The survey answers belong to the authors and are not public; access would have to come from them. The invitation frame was built by the authors from the CCD and the Private School Survey of the National Center for Education Statistics (public). The linked covariates come from the National Longitudinal School Database (Carroll et al., 2023), the Stanford Education Data Archive and Census block group data. The build downloaded nothing. The second check downloaded the public 2023-24 CCD lunch file (about 14 MB, from the National Center for Education Statistics) and the first 512 kilobytes of the membership file, only to test the reader. Neither is in the repository, which holds no data.

## 8. How to run it
Python 3.11 with numpy and pandas; the tests also need statsmodels. From the folder `improved/`:
```
python3 code/make_fake.py inputs/fake          # made-up files, seed 5038
python3 code/run_all.py inputs/fake --out out   # the chain; --set switch=value for an option
python3 test/test_chain.py inputs/fake
python3 test/plant_errors.py inputs/fake
python3 test/switches.py inputs/fake out/switch_effects.tsv
```
With the real data, the four files go in one folder with the column names of `code/make_fake.py`, and the answer codes in `code/settings.json` are set to the questionnaire's.

## 9. Files
- `code/`: `run_all.py` (one command), `pipeline.py` (steps 1 to 6), `settings.json` (switches and answer codes), `make_fake.py` (made-up inputs).
- `test/`: the two independent versions (`indep.py`, `indep_controls.py`), the tests, the planted errors, the switch check, and the printed targets (`targets.tsv`).
- `inputs/SOURCES.tsv`: the made-up files with their seed and checksums. The files themselves are not in the repository; `code/make_fake.py` makes them again, identical.
- `out/`: runs on made-up data only. The numbers in it mean nothing about schools.
- `log/frozen.txt`: the note written before any code ran. `log/`: also the default run, the test and planted-error records, and the DataCite search (no candidate).
