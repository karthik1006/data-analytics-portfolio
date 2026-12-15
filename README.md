# Karthikeya Toleti | Data & Analytics Portfolio

Two reproducible SQL and Python projects for operational decisions. [Download both projects, source code, and tests](Karthikeya_Toleti_Data_Portfolio.zip).

## NYCHA Water Billing Lab

**Why did the bill fall while daily water use rose?** For South Jamaica II, billed charges fell from $61,212.35 in April 2025 to $58,185.15 in May. The same 17 meters had shorter billing windows (29–30 days versus 32). Billed volume fell, but the sum of the meters’ daily usage rose from 151.66 to 156.40 HCF/day. Six water readings in each month were estimated, so a lower bill by itself isn’t evidence of conservation.

The pipeline joins water and sewer billing lines without double-counting usage, checks meter coverage, and exposes source bill IDs. It refuses comparisons when days, charges, or coverage are unreliable. Built from [public NYCHA data](https://data.cityofnewyork.us/d/66be-66yr), inspired by my Louisiana Tech graduate work.

## Olist Delivery Promise Audit

**Which delivery lane would I investigate first?** Historical data from [Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) points to São Paulo sellers shipping to Rio de Janeiro: 1,147 of 8,048 eligible single-seller deliveries were late, including 761 at least seven days late. In the full delivered-order analysis, 62.42% of reviewed late orders received 1–2 stars versus 9.27% of reviewed on-time orders. That is an association, not a causal estimate.

SQL enforces one row per order, handles multiple reviews and item rows, and ranks lanes by late volume, rate, and severity. The next step is to split waiting time before carrier handoff from time in transit before assigning a cause.

## Browse the code on GitHub

| Project | Python | SQL |
| --- | --- | --- |
| NYCHA Water Billing Lab | [water_billing.py](water_billing.py) | [monthly.sql](monthly.sql) |
| Olist Delivery Promise Audit | [analyze.py](analyze.py) | [eligible.sql](eligible.sql) |

These copies make the main code easy to review without unzipping anything.
To run either project with its expected folder layout, tests, and example data,
[download the complete source ZIP](https://raw.githubusercontent.com/karthik1006/data-analytics-portfolio/main/Karthikeya_Toleti_Data_Portfolio.zip).

## Run locally

Unzip the bundle. Each project includes a README, Python and SQL source, reproducible output, and tests. Python 3.10+ is enough; no paid services required. The NYCHA example ships with a public data sample. The Olist project uses the original company dataset ZIP linked above; only aggregates are included here.

15 offline tests cover the two projects.


## Academic Projects

These case studies summarize my coursework and individual contributions. The original notebooks, datasets, and team code are not included in this repository.

### Credit Card Fraud Detection

**Question:** Can transaction data distinguish fraudulent card activity from legitimate transactions?

I prepared and transformed transaction records with SQL and Python in Jupyter, then trained and evaluated two classifiers: logistic regression and random forest. This was an academic modeling project, not a deployed fraud-monitoring system.

### Hospital Management System

**Goal:** Prepare manually maintained patient and staff records for integration into a team-built hospital management system.

My contribution was data preparation and validation. I cleaned and transformed the records in Python, handled outliers, and checked the prepared data before integration. No patient or staff records are included here.
