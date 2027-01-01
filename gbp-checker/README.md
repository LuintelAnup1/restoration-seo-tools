# Google Business Profile Health Check (restoration companies)

Single self-contained page (`index.html`). Open through a local server (see `../README.md`).

## What it does

- **Profile details (optional):** business name, website, main loss type, service area, main
  phone and Google Business Profile/Maps link. Prefilled with placeholder data
  (`Example Restoration`, `https://restorationtest.xyz`, `Sample City, TX`, `+1 555 555 0100`).
  These label the report and copied summary and are never sent anywhere. **Clear profile** empties
  them.
- **25 checks** across five groups, 5 checks per group: categories & basics; services &
  description; reviews; photos, posts & Q&A; links & access.
- Each **Yes** is 4 points (maximum 100). **No** and **Not sure** score 0 and enter the fix list;
  **Not sure** is tagged "(check this)". Unanswered questions score 0; the progress counter shows
  what remains.
- Each check has a fix horizon: **Today**, **This week** or **This month**. Fix-list items show the
  tag, and the copied summary ends with a **30-day fix plan** grouped by horizon.
- Bands: 80–100 Map-ready, 50–79 Leaks to fix, 0–49 Big gaps.
- Results panel: profile line, score ring, band text, five category bars (each out of 20), top 5
  prioritized fixes with tips, and a "plus N more" note pointing to the copied summary.
- **Share URL:** answers (`a=` 25 chars, `y`/`n`/`u`/`_`) and profile fields (`n`, `u`, `m`, `t`,
  `c`, `p`, `a` last) are encoded so **Copy result link** reopens the same report.
- **Copy summary:** profile details, score, per-question answers and fixes with horizon, 30-day
  plan, and the share link. Print/PDF has its own stylesheet.
- **Embed mode** `?embed=1`: hides page chrome and secondary actions, stacks the layout, shows
  "GBP checker by Restoration SEO Agency".

The page states it is a self-assessment, not affiliated with Google, not official ranking
factors. Thresholds (25 reviews, 3 new reviews a month, 20 photos, 5 Q&As) are labelled
practitioner targets. Profile details are not validated as URLs; they are labels only.

## Editing

- Questions and tips exist twice: static HTML (`data-q` cards with `.seg-btn` buttons) and the
  `QUESTIONS` array in the inline script. Keep ids, labels, tips and `when` horizons in sync.
- Profile fields: `gbp-name`, `gbp-url`, `gbp-loss`, `gbp-area`, `gbp-phone`, `gbp-maps`.
  `EXAMPLE_PROFILE` holds the placeholder example; `loadExampleProfile()` runs when the URL has no
  profile params.
- Scoring: `POINTS = 4` in the script. If you change the number of checks, update `POINTS`,
  the group max (currently 20) in CSS/JS copy, the score bands and the visible copy + JSON-LD.
- The page's own JSON-LD is the bottom `application/ld+json` block; update it if you edit the
  visible FAQ.
- Canonical: `https://restorationseoagency.com/tools/gbp-checker/`.

## Testing

The page was verified in Chromium against: start state, 25 questions, placeholder profile prefill, profile line,
all-yes score 100 / Map-ready, 5/5 per group, deductions (4 points per check), fix order, horizon
tags, tip visibility, copy summary (profile, fixes with horizon, 30-day plan), share URL encoding
and restore of answers + profile, editing profile details, Clear profile, FAQ parity, mobile
overflow, embed mode, console errors.
