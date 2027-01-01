# Restoration SEO ROI Calculator

Standalone, zero-dependency calculator page at `index.html`. Open it through a local server
(see `../README.md`).

## What it does

- Inputs: loss type (fills a consensus job value), average job value, close rate, gross margin,
  extra leads from SEO per month, monthly SEO spend.
- Outputs: added revenue, added gross profit, return on SEO spend, cost per booked job, break-even
  jobs (and equivalent leads), a 12-month view, and comparison bars.
- Shareable link: inputs live in the query string, for example
  `?type=water&job=4000&close=35&margin=40&leads=15&spend=899`.
- Copy summary as text; print/save as PDF.
- Embed mode `?embed=1` hides page chrome and shows the widget plus
  "Calculator by Restoration SEO Agency".

## Where the starting job values come from

`job-values.json` holds the dated cost guides, extraction patterns, consensus rule and defaults.
The loss-type `<option data-value>` attributes, the "Starting job values" table, its caption and
its note are regenerated from it by `../scripts/validate_job_values.py --apply`. Do not hand-edit
those numbers; update the JSON (or verify sources) and run the script.

- Consensus rule: median of the central estimate from Angi, HomeGuide and Fixr guides updated in
  the last 24 months, rounded to the nearest $500. Cross-check guides do not vote.
- Reconstruction has no qualifying guide; it stays a labelled placeholder ($20,000).
- Close rate (35%), gross margin (40%), leads (15) and spend ($899) are planning assumptions, not
  published benchmarks. The FAQ and the table note say so.

Quarterly routine:

```bash
python3 scripts/validate_job_values.py
# if a core guide is manual_due (Angi blocks bots), check it and record it:
python3 scripts/validate_job_values.py --verify angi-water=3904
python3 scripts/validate_job_values.py --apply
```

The script writes `docs/job-values-report.json` and exits 1 when something needs attention.

## Refreshing values from GitHub (quarterly workflow)

`.github/workflows/validate-job-values.yml` runs this script every quarter (1 January, 1 April,
1 July and 1 October at 09:15 UTC) and can also be started by hand from **Actions → Validate job
values → Run workflow**.

1. Leave the four Angi fields empty if the stored Angi figures are still within 90 days. If a
   manual check is due, the run stops and names the Angi sources; check each figure on Angi, then
   run the workflow again with all four values (water, fire, mold, storm) filled in.
2. A clean run commits its changes to a `job-values/<date>-run<N>` branch and opens a pull request
   with the consensus table, every core guide's status and the report diff.
3. Review the pull request and merge it, then copy `roi-calculator/index.html`,
   `roi-calculator/job-values.json` and `docs/job-values-report.json` to the live site and deploy.

The workflow fails and changes nothing when a core guide cannot be verified or Angi needs a human
check. The report is also published live at
`https://restorationseoagency.com/tools/docs/job-values-report.json`.

## Editing the page

In the `<script>` block near the bottom of `index.html`:

- `DEFAULTS` — starting inputs (`type`, `close`, `margin`, `leads`, `spend`).
- `LOSS_LABELS` — display names for loss types.
- `typeValue()` reads the job value from the selected `<option data-value>`, so option values are
  the only place the job defaults live at runtime.

The table between `<!-- JOB-VALUES-ROWS:START -->` and `<!-- JOB-VALUES-ROWS:END -->`, the caption
markers and the note markers are written by the validator. If you edit the FAQ copy, update the
matching JSON-LD FAQPage.

## Publishing notes

- Canonical and `og:url` assume `https://restorationseoagency.com/tools/roi-calculator/`.
- Outbound links carry `utm_source=roi-calculator&utm_medium=tool&utm_campaign=…`.
- `assets/` holds local copies of the brand logo and Manrope/Inter woff2 fonts.
- No tracking, cookies or storage. `history.replaceState` only rewrites the address bar with the
  current inputs so refresh keeps the estimate.
- JSON-LD graph: `WebApplication` (free offer, publisher pointing at
  `https://restorationseoagency.com/#organization`) and `FAQPage` matching the visible FAQ.
