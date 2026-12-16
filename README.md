# SG Tech Pay

Singapore developer and data pay, on one page. Monthly wages by role, where professional posts are open, and how that has moved since 2016.

**Live site:** [ahkarhein0.github.io/sg-job-salary-dashboard](https://ahkarhein0.github.io/sg-job-salary-dashboard/)

GitHub Actions builds `dashboard/` and publishes that static site on every push to `main`.

![Hero and pay-by-role chart. Software developer median is S$7,808.](docs/screenshots/overview.png)

The figures are Ministry of Manpower survey statistics published on [data.gov.sg](https://data.gov.sg). This repository does not contain scraped job ads.

## What it shows

**Pay by role.** For each tech occupation, the bar is the 25th to 75th percentile of monthly pay and the number is the median. The page opens on software and data roles. Filters cover role family, industry, and gross or basic pay.

**Open professional posts.** The latest quarter of unfilled posts by industry, and the same series over time. The time chart filters by industry and year.

Wages are the June 2025 Occupational Wage Survey: full-time resident employees in private establishments with at least 25 staff. Monthly gross pay includes allowances and overtime and excludes bonuses, employer CPF and stock options. Vacancy counts are rounded Labour Market Survey figures for professionals, managers, executives and technicians. That group is broader than software and data jobs. Industry series are published separately and are not added together.

![Vacancy bars for 2026 Q2 and the information-and-communications trend.](docs/screenshots/vacancies.png)

## Data source

Used, and allowed: three Ministry of Manpower datasets on data.gov.sg, under the [Singapore Open Data Licence version 1.0](https://data.gov.sg/open-data-licence). The licence permits download, redistribution and derived applications with attribution. It does not permit suggesting that MOM endorses this dashboard.

| Dataset | Used for |
| --- | --- |
| [Resident Occupational Wages, June 2025](https://data.gov.sg/datasets/d_9917e751f7498502f70052a940a3f312/view) | National monthly wage percentiles |
| [Resident Occupational Wages by Industry, June 2025](https://data.gov.sg/datasets/d_523d376ff1d501a338add925f3313fd1/view) | The same percentiles by industry |
| [Job vacancies by industry and occupation, quarterly](https://data.gov.sg/datasets/d_d3f02543c4d0dd197c56637eefc32624/view) | Unfilled posts from 1998 Q1 to 2026 Q2 |

Collected on 16 December 2026 from the public download API. The collector waits six seconds between calls so it stays inside the unauthenticated rate limit. No API key.

Not used: MyCareersFuture. Checked on 16 December 2026. `robots.txt` allows a general crawler (`User-agent: *` with an empty `Disallow`) and blocks `meta-externalagent`. The [terms of use](https://www.mycareersfuture.gov.sg/terms-of-use), updated 19 November 2026, grant visitors only a personal, non-transferable licence. Sections 7, 15 and 16 prohibit reproducing, storing or distributing the site's content without written permission. This project does not call that site.

Those terms are why the tables have no employer names, skill lists or job-ad URLs. Columns for those fields exist in SQLite and are null. The demand chart is vacancy counts, which is the hiring breakdown these open tables actually publish.

## Pipeline

1. `collector/collect.py` downloads the three CSVs.
2. `collector/transform.py` keeps the developer and data occupations, drops suppressed cells, and rejects percentile bands that are out of order. Vacancy cleaning keeps one series, professionals, managers, executives and technicians, so overlapping occupation groups are not mixed.
3. The script writes `data/sg_tech.sqlite` and `dashboard/public/data/dashboard.json`.
4. The React app fetches that JSON. `npm run build` produces a static site.

This commit contains **31** national occupation rows, **110** industry wage rows and **628** quarterly vacancy observations. Job advertisements collected: **0**.

## Run it

Python 3.11 or newer. Node 20 or newer for the dashboard.

```bash
python3 -m unittest discover -s collector -v
python3 collector/collect.py
cd dashboard
npm install
npm run dev
```

Vite prints a local URL. A refresh of the collector takes about half a minute because of the pause between API calls. The committed JSON is enough to build the site with no network:

```bash
cd dashboard
npm install
npm run build
```

`dashboard/dist` is the static site. The published copy is [https://ahkarhein0.github.io/sg-job-salary-dashboard/](https://ahkarhein0.github.io/sg-job-salary-dashboard/). `.github/workflows/pages.yml` deploys it when `main` changes.

## Stack

Python 3 standard library, SQLite, React and Vite. Charts are drawn in the page, with no chart library and no secrets.

## Limits

Wage percentiles are one survey vintage, June 2025, so pay is not a time series. Skill demand, employer names and posting URLs are not in these datasets. A newer wage release will be a new dataset id in `collector/collect.py`.
