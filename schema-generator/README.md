# Restoration Schema Generator

Single self-contained page (`index.html`). Open through a local server (see `../README.md`).

## What it builds

One JSON-LD graph from the form:

- `HomeAndConstructionBusiness` (default), `GeneralContractor`, `EmergencyService` or
  `LocalBusiness` with: `name`, `alternateName` (one or many), `legalName`, `description`,
  `slogan`, `url`, `telephone`, `email`, `foundingDate`, `founder` (Person), `priceRange`,
  `paymentAccepted`, `currenciesAccepted`, `address` (street optional for service-area
  businesses), `geo` (GeoCoordinates), `hasMap`, `areaServed` cities, `openingHoursSpecification`,
  `logo`, `image` (one or many), `sameAs` profiles and `knowsAbout` topics.
- Opening hours: tick **Open 24 hours a day, every day** for one 00:00–23:59 schedule for all
  seven days, or leave it unticked and set opening and closing times per day / tick Closed.
  Days with identical times are grouped into one `OpeningHoursSpecification`, closed days are
  left out, and a day with only one time or a closing time before the opening time is skipped
  with a warning.
- One `Service` node per selected loss type or custom service, linked with `provider: {"@id": …}`.
- Optional `FAQPage` built from FAQ rows: each row has a separate Question input, an Answer box, a Remove button, and **+ Add FAQ** adds another row. Empty rows are ignored; a row with only one side filled in is skipped with a warning. `Clear form` leaves one empty row.

It deliberately does not emit `AggregateRating` (self-serving reviews on your own site are not
eligible for Google review snippets) and does not invent locations.

## Placeholder data

The form loads with clearly placeholder example data at **`https://restorationtest.xyz`**
(Example Restoration, Sample City, +1 555 555 0100). No real-looking business name or domain is
used. **Clear form** empties every field, including the weekly hours grid.

## Behaviour

- Required-field problems put the output in **Draft** and list what to add.
- Warnings (phone format, missing sameAs, no hours set, half-filled FAQ row, invalid optional URL
  or founding date, incomplete opening-hours row) leave the status at **Ready, with notes**.
- Website URLs without a scheme are normalised to `https://`; invalid hosts are rejected as Draft.
- Optional fields are only emitted when filled in; a single value is written as a string, more
  than one as an array (`alternateName`, `image`, `knowsAbout`).
- Output: copy the full `<script type="application/ld+json">` tag, download `.json`, or open
  Google's Rich Results Test.
- Everything runs client-side; no cookies, no storage, no requests.

## Testing

The page was verified in Chromium against: graph shape, new LocalBusiness properties, custom weekly hours
grouping and 24/7 toggle, invalid-hours warnings, geo/hasMap, invalid optional-field handling,
placeholder domain check, Service/FAQ nodes, no AggregateRating, URL normalisation, FAQ parity,
mobile overflow, console errors.

## Editing

- Form fields and page copy are in `index.html`; generation logic is in the inline script
  (`build()`), exposed as `window.__rsaBuildSchema` for QA.
- Hours rows use `data-day` and `data-part` (`open` / `close` / `closed`) inputs; ids are
  `hours-{mon..sun}-{open|close}`.
- `EXAMPLE` and `EXAMPLE_HOURS` in the script define the prefilled placeholder example.
- The page's own structured data is the bottom `application/ld+json` block. If you edit the
  visible FAQ, change that block to match.
- Canonical: `https://restorationseoagency.com/tools/schema-generator/`.
