# Contributing to WageGrid

WageGrid republishes BLS OEWS estimates. Do not invent wages, percentiles,
employment counts, or citations.

## Add a metro

1. Add the official OEWS metropolitan area to `catalog/metros.json`.
   - `area_code` is the 5-digit OEWS area code.
   - `bls_area_code` is the 7-digit code used in `OEUM` series IDs.
   - `slug`, `name`, and `short_name` must be unique.
2. Refresh the seed from BLS:

```bash
python3 scripts/fetch_oews.py
```

3. Rebuild and test:

```bash
python3 scripts/build.py
python3 -m unittest discover -s tests -v
```

Every catalog metro × occupation pair must have a seed observation. If BLS
suppresses a cell, leave the value `null` and list the field in `suppressed`.

## Add an occupation

1. Add the 2018 SOC occupation to `catalog/occupations.json`.
2. If OEWS typically publishes the occupation annual-only, set `"annual_only": true`.
3. Refresh the seed, rebuild, and run the tests.

Do not convert annual wages to hourly. Do not fill a blank cell from another
metro, from the mean, or from a percentile that is not in the seed.

## Tests

```bash
python3 scripts/build.py
python3 -m unittest discover -s tests -v
node --test tests/compare.test.cjs
```

HTML dollar amounts must match a seed wage or a gap between two published
annual medians. Teacher pages must omit hourly wages when OEWS withholds them.
The `/compare/` tool reads `dist/compare/oews-may2025.json`, which is a
straight export of the seed. Equivalent-salary results are occupational wage
ratios, not a cost-of-living index.

## Data rules

- Cite `U.S. Bureau of Labor Statistics, Occupational Employment and Wage Statistics, May 2025.`
- OEWS covers wage-and-salary workers and excludes the self-employed.
- Keep `dist/` in the repo after a successful rebuild.
