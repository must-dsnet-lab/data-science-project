# Historical Video Game Sales and Regional Performance

Data Science group project, Macau University of Science and Technology. Technical report and reproducibility record.

## 1. Problem definition

Publishers can use historical sales records to understand how recorded demand varied across release platforms and geographic regions. We study a game release on one platform as one observation. The prediction task estimates recorded cumulative sales, measured in millions of copies, for North America, Japan, PAL, and Other. We use PAL and Other as defined by the source. PS4 is the primary historical evaluation case, and separate holdouts extend regional estimation to other supported platforms and release windows.

1. **Global concentration.** How do typical sales and the share captured by the highest-selling records vary across release periods, genres, platforms, publishers, and developers?
2. **Regional composition.** How do regional shares vary across genres and platforms, and how does uneven regional coverage limit these comparisons?
3. **Regional estimation.** Given release metadata and a candidate platform, what error do regional sales estimates achieve on unseen historical titles, and how often do the estimates identify the leading region on comparable PS4 records?

The third question reflects the revised goal following instructor feedback and evaluates geographic sales separately for a specified platform.

## 2. Data acquisition

We obtained the Kaggle snapshot published by `bhushandivekar`. The project retained the Raw file verbatim and recorded its SHA-256 fingerprint. Raw contains **64,016 rows and 14 columns**. The publisher's Cleaned file contains 18,832 rows and 8 columns and provides a reference for checking field changes and imputation. The four regional sales fields are present in Raw. [Source record and file fingerprints](data_source.md)

## 3. Data preparation

We parsed release dates and normalized titles and platform keys. We audited zero sales, missing values, exact duplicates, and same-title, same-platform candidates. Recorded zeros remained valid values. The aligned Cleaned records showed that **14,709** blank critic scores became 7.3, and **112** Raw scores already equaled 7.3. The workflow preserved the Raw missingness. The prediction features rely on metadata available before release. [Missingness audit](missing_values_audit.md) · [Date and record-key audit](date_and_key_audit.md)

The main sample includes **17,102** records released in 2000–2018 with usable total sales, representing 90.8% of records with both a release date and a total-sales value. Recorded total sales become sparse after 2018, with no such observations in the 2021–2024 part of this snapshot. We worked with all Raw records for coverage checks. [Sample ledger](sample_preparation.md) · [Year coverage](global_sales_analysis.md)

Regional composition requires four valid regional values, positive denominators, and a regional sum within 0.025 million copies of recorded global sales. This accounts for rounding across the four components and the total. **2,049** main-sample records met this rule. Each regional model only requires an observed value for its own target, so more records can be used for single-region estimation. [Comparable-record rules](sample_preparation.md)

**Coverage and selection.** In the training window, global sales were recorded for **1,379 of 6,866** PC records (20.08%) and **196 of 409** PS4 records (47.92%). None of those 1,379 PC records had an observed Japanese sales value. Among training records with observed global sales, four-region comparability was **1.16%** for positive sales below 0.1 million copies and **49.20%** for sales of at least 1 million copies. Million-selling records made up **7.83%** of the training main sample and **33.07%** of its four-region-comparable subset. The regional charts therefore describe a subset with much greater representation of commercially successful records. [Coverage by year, platform, and sales band](sales_coverage_analysis.md)

![Four-region coverage by global sales band](../reports/eda_coverage/four_region_coverage_by_sales.png)

## 4. Exploratory analysis and visualization

**Global concentration.** Among the **15,141** records from 2000–2015, the highest-selling **1,515** records accounted for **56.32%** of recorded global sales. The median record had sales of 0.12 million copies. [Concentration analysis and underlying values](global_sales_analysis.md)

![Cumulative sales curve for 2000–2015](../reports/r07_global_sales/global_sales_concentration.png)

The headline share masks substantial differences. From the 2000–2003 to the 2012–2015 release cohort, the median fell from **0.17 to 0.10 million copies**, while the within-cohort top-decile share rose from **51.20% to 63.11%**. Across platforms, PC had a median of **0.01 million** and a top-decile share of **80.85%**, compared with **0.21 million** and **50.90%** for PS2. These figures describe releases in the sample and are subject to differences in sales coverage and observation horizons. The underlying table also compares genres, publishers, and developers. Only 12 developer labels met the 100-record threshold and together covered 14.64% of records. [Sales segments and threshold](global_sales_segments.md)

![Median and top-decile share by release cohort](../reports/eda_global_segments/global_sales_cohorts.png)

**Regional composition.** The training window contains **1,763 of 15,141** comparable records across all platforms and **82 of 196** on PS4. We averaged each record's regional shares with equal weight, then separately pooled sales across records. North America led in both calculations for all platforms, while PAL led in both for PS4. Japan's share across platforms was **16.61%** with equal record weights and **7.69%** by pooled sales. Higher-sales records therefore reduce Japan's share when they receive more weight. [Regional shares and denominators](regional_sales_analysis.md)

![Regional shares by weighting method](../reports/r08_regional_sales/regional_sales_shares.png)

Among supported genre groups, Japan's pooled share was **18.16% for Role-Playing** games (237 comparable records) and **2.90% for Shooter** games (269). With equal record weights the shares were **29.02%** and **6.26%**, respectively. PAL's pooled share was **46.71%** on PS4 and **30.99%** on X360. Only **16 of 295** observed platform–genre combinations met the reporting threshold of 30 comparable records, including zero PS4 combinations. The overall PS4 shares support a platform-level description, and the cross-tabulation reveals how small the same-genre PS4 samples are. [Regional comparisons within genres and platforms](regional_sales_segments.md)

![Selected genre and platform comparisons of regional shares](../reports/eda_regional_segments/regional_segment_shares.png)

**Sensitivity to flagged records.** Excluding all 171 training records flagged as same-title, same-platform candidates changed the overall top-decile share from **56.32% to 56.33%**. Pooled regional shares each changed by at most about **0.05 percentage points**. This check tests the main descriptive results under a conservative exclusion rule. [Sensitivity results](sales_coverage_analysis.md#同标题同平台候选的敏感性)

## 5. Modeling

We retained all 2000–2015 records in the training period. From the 2016–2018 candidate set, we removed **102** records whose normalized title appeared in training, leaving **1,859** unseen-title records and zero title-group overlap. The PS4 test subset contains **650** records. This protects the unseen-title evaluation when the same game was released on several platforms. [Split rules and membership fingerprints](model_split.md)

For each target we compare a training-median baseline with ridge regression using platform, genre, publisher, developer, and release year. In each of five title-grouped validation folds, encoding, year standardization, and regression fitting use the other four folds. Categories observed at least ten times in a fit receive their own binary columns. Rare and unseen values share a column, with a separate column for missing values. We fit ridge on `log1p(sales / 0.01)` with a coefficient penalty of 10 and convert predictions back to sales units. [Baseline](median_baseline.md) · [Feature encoding and model](sales_regression.md)

In training-period validation, ridge reduced MAE for all four regions across platforms. On the PS4 validation subset for Japan, the median baseline achieved **0.056095** million copies MAE, versus **0.058102** for ridge, over 105 observed sales records. We kept both methods fixed for the final evaluation. [Four-region training validation](regional_models.md)

The historical extension refits both models for two earlier release cohorts. Each fit uses earlier releases and excludes holdout titles already present in its training window on any platform. A platform qualifies for a cohort when each of its four regional targets has at least 10 observed training labels and 30 observed holdout labels. The three cohorts jointly cover eight platforms and 36 platform–year combinations. [Model and split checks for the earlier windows](historical_prediction_windows.md)

| Training releases | Holdout releases | Unseen-title records | Eligible platforms |
| --- | --- | ---: | --- |
| 2000–2009 | 2010–2012 | 3,236 | DS, PS3, PSP, Wii, Xbox 360 |
| 2000–2012 | 2013–2015 | 1,720 | 3DS, PS3, PS Vita, Xbox 360 |
| 2000–2015 | 2016–2018 | 1,859 | 3DS, PS4, PS Vita |

## 6. Evaluation and interpretation

We refit both methods on the full early training window. Within each region both methods used the same PS4 test records with observed labels. MAE and RMSE are in millions of copies. R² is unitless.

| Region | Test records | Median MAE | Ridge MAE | Median RMSE | Ridge RMSE | Median R² | Ridge R² |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| North America | 505 | 0.191960 | **0.173285** | 0.513743 | **0.450623** | −0.029753 | 0.207739 |
| Japan | 332 | **0.046807** | 0.047346 | 0.115881 | **0.109516** | −0.030702 | 0.079410 |
| PAL | 288 | 0.403958 | **0.360517** | 1.125418 | **1.010518** | −0.139259 | 0.081492 |
| Other | 538 | **0.076989** | 0.078719 | 0.241240 | **0.211383** | −0.103454 | 0.152781 |

Ridge reduced MAE in North America and PAL and reduced RMSE in every region. The median baseline retained the lowest MAE in Japan and Other. For Japan, the baseline's mean absolute error was about **46,807 copies**, compared with **47,346** for ridge. The two error metrics emphasize different aspects of performance. [Full PS4 evaluation and predicted sales example](ps4_holdout_evaluation.md)

The leading-region test uses **151 four-region-comparable PS4 records**, or 23.23% of the 650 PS4 test records. We rounded each region's sales to 0.01 million copies. Of these records, 5 had tied actual leaders, leaving 146 for accuracy. A predicted tie counts as unresolved and receives no hit in that denominator. The median baseline hit **54/146 (36.99%)**. Ridge hit **83/146 (56.85%)**, a gain of **19.86 percentage points**, with six unresolved predictions among the 146 records. Most additional hits came from PAL. Ridge identified only two of the 15 actual Japan leaders. [Leading-region results](ps4_holdout_evaluation.md)

**Platform and window results.** R19 added the 3DS and PS Vita in the 2016–2018 holdout. For Japan, ridge MAE was 0.086784 million copies on 112 3DS records and 0.019507 million on 288 PS Vita records. In the earlier R20 windows, ridge had lower MAE than the median baseline in 17 of 20 and 13 of 16 eligible platform–region comparisons, respectively. For PS3 in Japan, the ridge and median MAEs were 0.095893 and 0.089964 million copies in 2010–2012 (276 records), and 0.063062 and 0.068039 in 2013–2015 (204 records). This comparison illustrates why the application displays the error for each platform and release window. [R19 cross-platform holdout](platform_holdout_expansion.md) · [R20 historical holdouts](historical_prediction_windows.md)

**Limits.** Sales coverage varies by year, platform, and region. The figures summarize observed records, and the ranking test covers the comparable PS4 subset. The historical labels reflect a single data snapshot of recorded cumulative sales with a varying time since release. Prospective estimates for newer markets require dated, comparable regional labels and independent evaluation of a fixed observation horizon.

**Reproduction.** The inputs, commands, figures, and source commits are linked from the repository. [Reproduction commands](../README.md#从-raw-复现) · [Six-step evidence and team review](defense_and_review.md)

## Local Streamlit platform

The local Streamlit app connects the research questions to checksum-verified audit and main tables, the exploratory methods, and the historical evaluations. [Six-step evidence](defense_and_review.md) · [R06 sample preparation](sample_preparation.md)

The historical prediction form filters release years and genres to the chosen platform and window. Publisher and developer can be searched, added manually, or left blank. The app presents four regional ridge estimates, the training medians, holdout counts, and MAEs. For a 2017 PS4 Action release with publisher `Example Studio (unseen)` and a blank developer, the displayed ridge estimates are **11.34** for North America, **3.66** for Japan, **11.31** for PAL, and **4.59** for Other, in units of 10,000 copies. North America and PAL tie when the estimates are rounded to the nearest 10,000 copies. [R20 page checks](historical_prediction_windows.md) · [Fixed PS4 case](ps4_holdout_evaluation.md)

The exploration page recalculates charts and tables when users filter by year, platform, or genre. The coverage view uses the audited Raw records and reports both Raw and main-sample denominators. Global concentration and regional composition use the 2000–2015 main sample, with region shares computed on four-region-comparable records. Filtering that window to PS4 yields **196 records**, of which **82** are comparable. PAL accounts for **43.04%** with equal record weights and **46.71%** with pooled sales. Exploration filters are independent of the prediction form and its last submitted result. [Exploration page checks](sales_exploration_dashboard.md) · [Regional share methods](regional_sales_analysis.md)

The scenario page accepts a planned release year and one of 79 audited release categories. It uses the nearest eligible historical year for supported platforms and reports the actual comparison conditions. A platform with insufficient evidence can show its observed label counts and, at the user's choice, a historical comparison platform. For a 2027 PS4 Action scenario with both organization fields blank, the app references PS4 2018. A PS5 scenario shows zero observed labels in all four regions. Choosing PS4 as an explicit comparison then displays PS4's historical reference estimates. These are labeled unvalidated scenarios. [Scenario reproduction steps](scenario_trial.md)

The original handoff recorded 45 passing tests. Representative checks cover exploration, the historical PS4 result, platform and release-window routing, and both supported and insufficient-data scenarios. [Reproduction evidence and demonstration](defense_and_review.md)

## Appendix B. Team contributions and development record

### Feng Sunzhou — sales analysis and visualization review

I rebuilt the sample from the verified Raw file (`r06-rebuild`) and reran the global, regional, segment and coverage analyses. All nine CSV tables and the sensitivity JSON matched the repository after line-ending normalization. All five figures matched pixel for pixel. [Data source](data_source.md) · [Coverage and sensitivity](sales_coverage_analysis.md)

I independently ranked the 15,141 game–platform records released in 2000–2015. The top 1,515 accounted for 2,981.60 of 5,294.07 million recorded copies (56.32%). Only 1,763 records (11.64%) qualified for regional comparisons. Releases with at least one million recorded copies made up 33.07% of that subset, compared with 7.83% of the full training sample. High-selling releases are therefore overrepresented even when each comparable record receives equal weight. [Concentration curve](../reports/r07_global_sales/global_sales_curve.csv) · [Coverage by sales band](../reports/eda_coverage/training_sales_band_coverage.csv)

I recalculated regional shares from individual records and cross-checked the totals by platform and genre. Among the 82 comparable PS4 records out of 196, PAL accounted for 43.04% when each record had equal weight and 46.71% when sales were pooled. [Regional results](../reports/r08_regional_sales/regional_sales_shares.csv) · [Segment tables](regional_sales_segments.md)

I added regression tests for a tie at the top-decile cutoff, observed zeros, incomplete regional records and the two weighting methods. On Python 3.12.12, `python -m unittest discover -s tests -v` passed all 51 tests, including the exploration filters. Both the Streamlit home page and health endpoint returned HTTP 200. [Sales summary tests](../tests/test_sales_summaries.py) · [Dashboard checks](../tests/test_dashboard_exploration.py)

### Feng Sunzhou — dashboard updates and validation

I added a Chinese–English switch across all three dashboard pages and labeled each bar with its value. The share axis stays between 0% and 100% when users scroll. I moved shared sample counts, coverage and total regional sales above the overall table. Each row now shows one region’s rank, sales, share and mean sales per comparable record. Grouped views retain their own sample counts and coverage. [Dashboard revision](https://github.com/must-dsnet-lab/data-science-project/commit/17ea23a1c5692053a0aa9a24647be92c496bb7e0)

I checked both weighting methods on the same 1,763 comparable records. Japan ranked third with equal record weights (16.61%) and fourth when sales were pooled (7.69%). Other moved from fourth (10.42%) to third (12.16%). Pooling gives more weight to releases with higher combined sales. The regional totals and per-record means stayed the same. [Regional sales table](../reports/r08_regional_sales/regional_sales_shares.csv)

I checked the English interface on all three pages and extended the dashboard tests to verify the four-region total, share ranks and mean sales after filtering. All 51 tests passed. [Exploration tests](../tests/test_dashboard_exploration.py) · [Pull request #4](https://github.com/must-dsnet-lab/data-science-project/pull/4)
