# Restoration SEO Tools

Free, browser-only tools for restoration and cleanup companies, by [Restoration SEO Agency](https://restorationseoagency.com/).

No signup, no email, no cookies, no tracking. Everything runs in the browser and the pages make no network requests.

| Tool | Live page | Source |
|---|---|---|
| **Restoration SEO ROI Calculator** | <https://restorationseoagency.com/tools/roi-calculator/> | [`roi-calculator/`](roi-calculator/) |
| **Restoration Schema Generator** | <https://restorationseoagency.com/tools/schema-generator/> | [`schema-generator/`](schema-generator/) |
| **Google Business Profile Health Check** | <https://restorationseoagency.com/tools/gbp-checker/> | [`gbp-checker/`](gbp-checker/) |

| ROI Calculator | Schema Generator | GBP Health Check |
|---|---|---|
| ![Restoration SEO ROI Calculator](docs/screenshots/roi-calculator.png) | ![Restoration Schema Generator](docs/screenshots/schema-generator.png) | ![Google Business Profile Health Check](docs/screenshots/gbp-checker.png) |

## The tools

### 1. Restoration SEO ROI Calculator

**Folder:** [`roi-calculator/`](roi-calculator/) · **Readme:** [`roi-calculator/README.md`](roi-calculator/README.md)

- Inputs: main loss type (fills a consensus job value), average job value, close rate, gross margin, extra booked-job leads from SEO per month and monthly SEO spend.
- Outputs: added revenue and gross profit per month, return on SEO spend, cost per booked job, break-even jobs and equivalent leads, a 12-month view and comparison bars.
- Shareable link (`?type=water&job=4000&close=35&margin=40&leads=15&spend=899`), copy as text, print/PDF, and embed mode (`?embed=1`).
- Starting job values come from published national cost guides: the median of each core guide's central estimate (Angi, HomeGuide, Fixr) using guides updated in the last 24 months, rounded to the nearest $500. Cross-check guides are reported but do not vote.
- Defaults as of 1 January 2027: water damage $4,000, fire and smoke $13,000, mold remediation $3,500, storm damage $9,000, sewage and biohazard $4,500. Reconstruction has no qualifying guide and stays a labelled placeholder ($20,000).
- Close rate, gross margin, leads and spend are editable planning assumptions, not published benchmarks.

### 2. Restoration Schema Generator

**Folder:** [`schema-generator/`](schema-generator/) · **Readme:** [`schema-generator/README.md`](schema-generator/README.md)

- Builds one JSON-LD `@graph` from a form: a `HomeAndConstructionBusiness`, `GeneralContractor`, `EmergencyService` or `LocalBusiness` node, one `Service` node per selected loss type or custom service, and an optional `FAQPage`.
- Covers name and alternate names, description, website, phone and email, address and service areas, optional `geo` and `hasMap`, opening hours (per-day or 24/7), `sameAs` profiles, logo and images, price range, payment and currencies accepted, `knowsAbout` topics and FAQs.
- Deliberately leaves out `AggregateRating`: self-serving reviews on your own site are not eligible for Google review snippets.
- Prefilled with clearly placeholder data at `https://restorationtest.xyz`; **Clear form** empties every field.
- Required-field problems put the output in Draft; warnings leave it Ready with notes. Copy the full `<script type="application/ld+json">` tag, download `.json`, or open Google's Rich Results Test.

### 3. Google Business Profile Health Check

**Folder:** [`gbp-checker/`](gbp-checker/) · **Readme:** [`gbp-checker/README.md`](gbp-checker/README.md)

- 25 self-assessment checks in 5 groups of 5: categories and basics; services and description; reviews; photos, posts and Q&A; links and access. Yes = 4 points, No / Not sure = 0.
- Each check carries a Today / This week / This month horizon. Results show the top 5 fixes, category bars and a 30-day fix plan in the copied summary.
- Shareable result link (answers and optional profile labels live in the query string). Optional profile labels are prefilled with placeholder data at `restorationtest.xyz`.
- Not affiliated with Google and not an official ranking-factor list; thresholds are labelled practitioner targets.

## Run locally

There is no build step. Serve the repository root with any static server:

```bash
git clone https://github.com/LuintelAnup1/restoration-seo-tools.git
cd restoration-seo-tools
python3 -m http.server 8000
```

Then open:

- `http://localhost:8000/roi-calculator/`
- `http://localhost:8000/schema-generator/`
- `http://localhost:8000/gbp-checker/`

Each tool is one self-contained `index.html` with local brand fonts and logos under its `assets/` folder. The relative links between the tools (`../schema-generator/`, `../gbp-checker/`) work both locally and under `/tools/` on the live site.

## Keeping the job values current

`roi-calculator/job-values.json` is the single source of truth for guide values, dates, extraction patterns, core/cross-check flags and defaults. `scripts/validate_job_values.py` fetches the guides, re-extracts each figure, recomputes the consensus, writes `docs/job-values-report.json`, and with `--apply` rewrites the calculator's option values, source table, caption and note.

```bash
pip install playwright && playwright install chromium
python3 scripts/validate_job_values.py
python3 scripts/validate_job_values.py --verify <source-id>=<value>   # manual source, e.g. angi-water=3904
python3 scripts/validate_job_values.py --apply
```

Angi blocks automated readers, so its four figures are checked in a browser and recorded with `--verify`; HomeGuide and the cross-check guides are fetched with Playwright; Fixr is read through `r.jina.ai`. See [`roi-calculator/README.md`](roi-calculator/README.md) for the consensus rule and the full routine. The 1 January 2027 run verified every core guide and all five computed defaults matched the calculator.

### Running the check from GitHub

The **Actions** tab has a **Validate job values** workflow. It runs on the quarterly schedule
(1 January, 1 April, 1 July and 1 October at 09:15 UTC) and on demand through **Run workflow**.

- A clean run commits to a `job-values/<date>-run<N>` branch and opens a pull request with the
  consensus table, every core guide's status and the updated report.
- If Angi needs its quarterly manual check, the run stops, changes nothing and names the Angi
  sources. Check each figure on Angi and run the workflow again with all four Angi values filled
  in (water, fire, mold, storm).
- The workflow fails and changes nothing if a core guide cannot be verified.

Merging a pull request updates this repository. The three live pages and the report at
`https://restorationseoagency.com/tools/docs/job-values-report.json` are then synced from the repo.

## Repository layout

```
.
├── LICENSE                        MIT (Restoration SEO Agency)
├── README.md
├── roi-calculator/
│   ├── index.html                 calculator page
│   ├── job-values.json            guide sources, dates, patterns, consensus rule, defaults
│   ├── README.md
│   └── assets/                    brand logo and fonts
├── schema-generator/
│   ├── index.html
│   ├── README.md
│   └── assets/
├── gbp-checker/
│   ├── index.html
│   ├── README.md
│   └── assets/
├── scripts/
│   └── validate_job_values.py     guide validation and consensus script
└── docs/
    ├── job-values-report.json     latest validation report
    └── screenshots/               README screenshots
```

## Privacy

The tools do not collect or transmit anything: no accounts, no cookies, no analytics, no storage. Shareable links keep the inputs in the URL you copy; nothing is sent anywhere unless you share that link yourself.

## Licence

MIT © 2027 Restoration SEO Agency. See [LICENSE](LICENSE).
