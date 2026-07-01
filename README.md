# Remote Patient Monitoring — Live Clinical Trials Dashboard

**Live app:** https://rpm-trials-dashboard.streamlit.app

A live dashboard over the public **ClinicalTrials.gov API v2** (no key required). It fetches fresh data on every load, sorted by most recently updated, and surfaces a few decision-useful views instead of dumping the raw API.

## Run it (one line, after cloning)

```bash
pip install -r requirements.txt && streamlit run app.py
```

Opens at `http://localhost:8501`.

## What it shows (and why)

- **Freshness banner** — the official `dataTimestamp` from the API plus the exact time this view fetched. Answers "is this actually live?" at a glance.
- **KPIs** — trials pulled, recruiting, completed, median enrollment. Quick read on the space.
- **One chart** — trials by status.
- **Recent-updates table** — newest-first, with a status filter. NCT ID, title, status, phase, enrollment, sponsor, last update, sites.
- **Refresh button** — clears cache and forces a live re-fetch (used to prove freshness in the walkthrough).

Raw API is intentionally not dumped — a couple of clear views beat twenty noisy ones.

## How it handles real API messiness

- **Pagination** via cursor (`nextPageToken`), capped at 200 records.
- **Missing fields** — every value is read with `.get()` / defaults; phase, enrollment, and dates are often absent and show `N/A` instead of crashing.
- **Errors** — timeouts, HTTP errors, and empty results each get a friendly message, not a stack trace.
- **Caching** — 10-min TTL for speed; Refresh forces a live call.

## Assumptions

- Scope = full-text term search on "remote patient monitoring".
- 200-study sample is enough for meaningful counts without hammering the API.
- "Fresh" = official `dataTimestamp` + newest-first sort.

## What I'd do next with more time

- Add a condition/keyword input so it's not hard-coded to one space.
- Add a "counts over time" trend from start dates.
- Cache to disk so cold loads are faster.

## Data note

Data on ClinicalTrials.gov refreshes Mon–Fri, generally before 9 a.m. ET. No API key is needed.
