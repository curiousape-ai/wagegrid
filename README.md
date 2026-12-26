# WageGrid

US occupational wages by metro, from BLS OEWS May 2025.

Slice: 20 metros × 25 occupations.

This repo is the GitHub home for the Nuttall #2 experiment.

## Slice

| Metro | OEWS area |
| --- | --- |
| Austin-Round Rock-San Marcos, TX | `12420` |
| Chicago-Naperville-Elgin, IL-IN | `16980` |
| Seattle-Tacoma-Bellevue, WA | `42660` |
| New York-Newark-Jersey City, NY-NJ | `35620` |
| Los Angeles-Long Beach-Anaheim, CA | `31080` |
| San Francisco-Oakland-Fremont, CA | `41860` |
| San Jose-Sunnyvale-Santa Clara, CA | `41940` |
| Dallas-Fort Worth-Arlington, TX | `19100` |
| Houston-Pasadena-The Woodlands, TX | `26420` |
| Washington-Arlington-Alexandria, DC-VA-MD-WV | `47900` |
| Boston-Cambridge-Newton, MA-NH | `14460` |
| Atlanta-Sandy Springs-Roswell, GA | `12060` |
| Miami-Fort Lauderdale-West Palm Beach, FL | `33100` |
| Phoenix-Mesa-Chandler, AZ | `38060` |
| Denver-Aurora-Centennial, CO | `19740` |
| Philadelphia-Camden-Wilmington, PA-NJ-DE-MD | `37980` |
| Minneapolis-St. Paul-Bloomington, MN-WI | `33460` |
| San Diego-Chula Vista-Carlsbad, CA | `41740` |
| Raleigh-Cary, NC | `39580` |
| Charlotte-Concord-Gastonia, NC-SC | `16740` |

Occupations (2018 SOC): software developers, registered nurses, accountants and auditors, electricians, plumbers, heavy truck drivers, retail supervisors, marketing managers, data scientists, civil engineers, elementary teachers, police officers, chefs, bartenders, construction laborers, HVAC, dental hygienists, physical therapists, web developers, financial and investment analysts, management analysts, graphic designers, child/family/school social workers, carpenters, medical assistants.

Every wage is an official OEWS estimate. Suppressed cells stay blank. Teachers are annual-only when OEWS withholds hourly. Cite BLS on every page. Ads are an empty AdSense stub.

The static `/compare/` tool lets a visitor pick one occupation and compare two or three metros. Equivalent-salary results are occupational wage ratios from published OEWS medians, not a cost-of-living index.

## Regenerate

```bash
python3 scripts/fetch_oews.py
python3 scripts/build.py
python3 -m unittest discover -s tests -v
```

`fetch_oews.py` tries the BLS metropolitan workbook (`oesm25ma.zip`), then falls back to the BLS Public Data API. Raw zip/xlsx land in `data/raw/` and are gitignored. The committed slice is `data/oews-may2025-seed.json` plus `data/SOURCE.md`.

Optional:

```bash
WAGEGRID_SITE_URL=https://your.domain python3 scripts/build.py
python3 scripts/fetch_oews.py --api-key "$BLS_API_KEY"
```

Build writes `dist/`: home, about, metro indexes, occupation comparisons, `/compare/`, 500 metro × occupation pages, sitemap, `robots.txt` (`Allow: /`), `llms.txt`, FAQ and Dataset JSON-LD, related links, a `404.html` hub page, and Cloudflare `_redirects` for slug aliases.

`python3 scripts/build.py --help` lists generator flags. `--site-url` overrides `WAGEGRID_SITE_URL`. The build fails if a catalog pair is missing from the seed.

## Deploy

```bash
wrangler pages deploy dist --project-name wagegrid
```

Then in Google Search Console, add the Pages hostname (or custom domain), verify, and submit `https://<host>/sitemap.xml`.

## Kill

14 days after the first indexable deploy: if Search Console shows no impressions and there is no money signal (AdSense / affiliate / lead), take the project down. Do not keep a dead slice online out of habit.

## Layout

```
catalog/                 metros + occupations
scripts/fetch_oews.py    BLS workbook or API → seed
scripts/build.py         seed → dist/
data/oews-may2025-seed.json
src/static/              styles, favicon, compare.js
tests/                   unittest coverage for seed, formatters, and HTML
dist/                    static site
```

See `CONTRIBUTING.md` before adding a metro or occupation.
