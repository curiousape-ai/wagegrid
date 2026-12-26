# WageGrid data source

All wages on WageGrid come from the U.S. Bureau of Labor Statistics
[Occupational Employment and Wage Statistics (OEWS)](https://www.bls.gov/oes/)
May 2025 estimates. WageGrid is not affiliated with BLS.

## Retrieval

- Period: May 2025 (published 2026)
- Method: BLS OEWS metropolitan workbook (oesm25ma.zip)
- Retrieved: 2026-12-26
- Catalog: `catalog/metros.json` × `catalog/occupations.json`
- Seed: `data/oews-may2025-seed.json`

Parsed the May 2025 metropolitan workbook `MSA_M2025_dl.xlsx` from official BLS `oesm25ma.zip` (https://www.bls.gov/oes/special.requests/oesm25ma.zip). The raw zip and xlsx are gitignored; this seed is the committed slice. Area codes and titles match the May 2025 OEWS metropolitan area definitions.

## Suppression

BLS withholds some estimates for quality or confidentiality. WageGrid leaves
those cells blank and lists the missing field names in `suppressed`. Do not
invent or interpolate missing wages.

Teachers and some other occupations are often published annual-only in OEWS
(no hourly mean or median). Show annual figures only when hourly cells are blank.

## License / terms

BLS publications are public-domain U.S. government works. Cite BLS OEWS May 2025
on every page that displays a wage. Re-run `python3 scripts/fetch_oews.py` to
refresh the seed from the current official tables or API.
