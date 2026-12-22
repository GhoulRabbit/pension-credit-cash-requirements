# How much cash do pension credits release?

Zirun Nie, Qiuzhen College, Tsinghua University. Version 1.0, 16 December 2026.

[Read the paper](paper.pdf) · [Replication log](REPRODUCED.txt) · [Source manifest](data/sources.json) · [Field dictionary](data/dictionary.csv)

An employer using a US defined-benefit pension funding credit can trigger a shortfall amortization calculation. The requirement reported before the offset already reflects that election. The paper recovers the no-election annual requirement during the window with no maturing bases and studies what changes when both annual decisions are removed.

For 166 plans, the annual reduction per dollar elected is 0.706 in 2023 and 1.028 in 2024. The direction of the second charge change is reproduced in 165 plans from the funding gaps and discount factors. In a 136-plan accounting scenario, the two conditional reductions sum to $4,596,516,995 and the joint reduction is $3,822,484,226. The difference of $774,032,769 is the inherited charge. These are conditional statutory cash floors. The underlying contributions and any response by a sponsor are separate quantities.

## Offline replication

Run from this directory with CPython 3.12.14, the version tested. All analysis code uses the standard library. Keep assertions enabled. Select a new output directory if preserving published artifacts.

```sh
python -B run.py --out fresh/results
python -B exhibits.py fresh
python -B check.py
```

The first command reads the frozen extract and generates every results table. The second builds fresh/exhibits.tex. The last checks the bundled results independently. To verify a rebuilt extract and its own results together, use the raw-source commands below and pass the new directory to check.py. For a direct in-place rerun use run.py, exhibits.py and check.py with no arguments.

The paper builds with XeLaTeX, Times New Roman and TeX Gyre Termes Math. Run XeLaTeX on paper.tex twice, with shell escape disabled. The delivery used TeX Live 2024. Source files include dynamic.tex, end.tex and the generated exhibits.tex. The numerical replication log compares tables and extract bytes, while the PDF is checked separately.

## Official public data

* [Department of Labor, Form 5500 datasets](https://www.dol.gov/agencies/ebsa/about-ebsa/our-activities/public-disclosure/foia/form-5500-datasets) provides Latest Schedule SB and H files for 2022, 2023 and 2024. [The guide](https://www.dol.gov/sites/dolgov/files/EBSA/about-ebsa/our-activities/public-disclosure/foia/form-5500-dataset-guide.pdf) describes versions and acknowledgment identifiers. The file names 2022.zip through 2024.zip refer to SB, with H prefixed for Schedule H.
* [IRS monthly yield curve tables](https://www.irs.gov/retirement-plans/monthly-yield-curve-tables) supplies the workbook through October 2026 saved as curve.xlsx. December spot rates price payments for January valuations. The segment inputs are taken directly from line 21 and compared with [IRS funding rates](https://www.irs.gov/retirement-plans/pension-plan-funding-segment-rates).
* The manuscript cites the applicable statutes, Treasury regulations and instructions. Data were accessed on December 16, 2026 Beijing time. These agency files change. Exact official URLs, byte counts and SHA-256 hashes are in data/sources.json.

The bundled ledger contains selected publicly disclosed financial columns and acknowledgment identifiers. It omits contact information and uses truncated hashes of the reported EIN and EIN–plan-number pair for linkage. A public filing can still be located by acknowledgment identifier. Blank source cells are preserved. For the analytic sample, blank credit components enter as zero when their totals reconcile. The core requires explicit 2022 shortfall zeros and explicit negative Schedule H termination responses. Units for amounts are valuation-date dollars. Rates in the extract are percentages and integer percentages in paired.csv are basis points.

## Reconstruction from the source files

```sh
python -B prepare.py raw clean/data --download
python -B run.py --data clean/data --out clean/results
python -B exhibits.py clean
python -B check.py clean
```

Without --download the first command reads a local source cache. If the agency replaces its Latest files, use the bundled extract to reproduce the original study. An explicit --refresh with a separate destination allows a new vintage. Its counts and the study-specific regression checks can differ. Compression bytes can also vary across Python and zlib builds.

## Reading the outputs

* data/flow.csv and results/annual_flow.csv, paired_flow.csv document the denominators.
* model.py constructs adjacent-year comparisons. results/annual.csv contains screened credit users. results/paired.csv includes all 283 reset pairs before the Schedule H screen. The field clean equal to 1 selects the 166-plan panel. The year suffix 23 or 24 denotes the valuation year.
* paths.py prices the four second-year outcomes. results/paths.csv uses the equal-factor scenario. results/scenarios.csv varies the additional gross accumulation factor on cash relative to retained credits.
* results/groups.csv, diagnostics.csv, decomposition.csv, omissions.csv and stress.csv give subgroup, reconstruction, accounting, issuer-omission and adverse-replacement checks. In stress.csv a replacement sets the no-use charge equal to the charge with use.
* results/nonusers.csv documents failures of the unchanged-schedule prediction among eligible nonusers. With explicit zero prefunding use, differences above one dollar occur in 12 of 82 observations in 2023 and 6 of 50 in 2024. These discrepancies and the imperfect reconstruction are discussed in the paper.
* check.py recalculates present values with decimal arithmetic, constructs the alternative balance sheets directly and checks 5,000 generated examples. It does not import the estimation code. The tests verify the stated sample and model calculations, without adjudicating the legal status of any particular filing.

## Citation

Zirun Nie (2026). *How much cash do pension credits release?* Working paper, version 1.0, December 16. The acknowledgment describes the work of Astra, an AI assistant from OpenAI, on the research and replication materials.

## 企业养老金预缴余额与最低现金缴款

美国企业养老金计划动用一美元预缴余额，最低现金缴款要求会减少多少？

在 166 个起始账目可核的计划里，每美元抵免对应的最低现金缴款减幅在 2023 年为 0.706 美元，2024 年为 1.028 美元。在另取的 136 个计划、现金与抵免按相同收益率滚存的情景下，把每年的单独减幅相加会多算约 7.74 亿美元。结果随大额计划及假设变化，衡量的是缴款要求，实际缴付金额另计。
