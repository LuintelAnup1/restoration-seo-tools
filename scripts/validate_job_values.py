#!/usr/bin/env python3
"""Validate the ROI calculator's starting job values against published cost guides.

The calculator's job values are planning defaults, not invoices. They are derived
from dated national cost guides and stored in roi-calculator/job-values.json.

Run quarterly (or monthly):

    python3 scripts/validate_job_values.py

What it does:
  * fetches every guide listed in job-values.json (direct pages with Playwright,
    Fixr pages through the r.jina.ai reader; see "verify" per source)
  * re-extracts the guide's central figure and compares it with the stored value
  * checks that the core guides are fresh (updated within max_source_age_months)
  * recomputes the consensus (median of core guides, rounded) and compares it
    with the calculator's current default
  * writes docs/job-values-report.json

Manual sources (Angi blocks automated readers) are reported as manual_due when
their last_verified date is older than the review cadence. After checking the
figure in a browser or through search, record it:

    python3 scripts/validate_job_values.py --verify angi-water=3904

Then, to adopt any consensus changes in job-values.json and the calculator page:

    python3 scripts/validate_job_values.py --apply

Exit code 1 means something needs a human look (unverified core guide, manual
check due, consensus drift, or review date passed). Cross-check guides that
fail to fetch are warnings only.
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import math
import re
import statistics
import sys
import urllib.request
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "roi-calculator" / "job-values.json"
HTML_PATH = ROOT / "roi-calculator" / "index.html"
REPORT_PATH = ROOT / "docs" / "job-values-report.json"

TODAY = dt.date.today()
SOURCE_TOLERANCE_PCT = 5.0
UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)

CAPTION_START = "<!-- JOB-VALUES-CAPTION:START -->"
CAPTION_END = "<!-- JOB-VALUES-CAPTION:END -->"
ROWS_START = "<!-- JOB-VALUES-ROWS:START -->"
ROWS_END = "<!-- JOB-VALUES-ROWS:END -->"
NOTE_START = "<!-- JOB-VALUES-NOTE:START -->"
NOTE_END = "<!-- JOB-VALUES-NOTE:END -->"


# ---------------------------------------------------------------------------
# Formatting helpers
# ---------------------------------------------------------------------------
def fmt_money(value) -> str:
    return "${:,.0f}".format(float(value))


def month_year(iso_date: str) -> str:
    d = dt.date.fromisoformat(iso_date)
    return f"{d.strftime('%b')} {d.year}"


def long_date(d: dt.date) -> str:
    return f"{d.day} {d.strftime('%B %Y')}"


def parse_number(raw) -> float:
    return float(re.sub(r"[^\d.]", "", str(raw)))


def pct_change(new: float, old: float) -> float:
    return (new - old) / old * 100.0 if old else 0.0


def round_to(value: float, step: int) -> int:
    q = (Decimal(str(value)) / Decimal(step)).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return int(q * step)


# ---------------------------------------------------------------------------
# Fetching
# ---------------------------------------------------------------------------
def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("**", "")).strip()


def fetch_jina(url: str) -> str:
    req = urllib.request.Request(
        "https://r.jina.ai/" + url,
        headers={"User-Agent": "Mozilla/5.0 (compatible; RestorationSEOAgencyValidator/1.0)"},
    )
    with urllib.request.urlopen(req, timeout=70) as resp:
        text = resp.read().decode("utf-8", "replace")
    if len(text) < 1500 or "This page could not be found" in text:
        raise RuntimeError("reader returned an error page")
    return text


def fetch_direct(urls: list[str]) -> dict[str, tuple[str | None, str | None]]:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:  # pragma: no cover
        raise SystemExit(
            "Playwright is required for direct fetches. Run:\n"
            "  pip install playwright && playwright install chromium"
        ) from exc
    out: dict[str, tuple[str | None, str | None]] = {}
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(user_agent=UA)
        for url in urls:
            page = ctx.new_page()
            try:
                page.goto(url, wait_until="domcontentloaded", timeout=45000)
                page.wait_for_timeout(1000)
                txt = page.evaluate("() => document.body ? document.body.innerText : ''")
                out[url] = (txt, None)
            except Exception as exc:  # noqa: BLE001 - report the fetch error per source
                out[url] = (None, str(exc)[:160])
            finally:
                page.close()
        browser.close()
    return out


def extract_central(text: str, extract: dict) -> tuple[float, list[int], str]:
    """Return (central_value, [low, high], matched_text) for the first matching pattern."""
    for pattern in extract.get("patterns", []):
        m = re.search(pattern, text, re.I)
        if not m:
            continue
        nums = [int(parse_number(g)) for g in m.groups() if g is not None and re.search(r"\d", g)]
        snippet = re.sub(r"\s+", " ", m.group(0))[:140]
        if len(nums) == 1:
            return float(nums[0]), [nums[0], nums[0]], snippet
        if len(nums) >= 2:
            return (nums[0] + nums[1]) / 2.0, [nums[0], nums[1]], snippet
    raise ValueError("figure pattern not found on the page")


# ---------------------------------------------------------------------------
# Validation core
# ---------------------------------------------------------------------------
def evaluate_sources(data: dict, direct_texts=None, jina_fetcher=fetch_jina, today: dt.date = TODAY) -> list[dict]:
    """Check every source. direct_texts maps url -> (text, error) and is injectable for tests."""
    cadence = int(data["review_cadence_days"])
    direct_sources = [s for s in data["sources"] if s["verify"] == "direct"]
    if direct_texts is None:
        direct_texts = fetch_direct([s["url"] for s in direct_sources])

    results: list[dict] = []
    jina_cache: dict[str, tuple[str | None, str | None]] = {}

    for src in data["sources"]:
        updated = dt.date.fromisoformat(src["updated"])
        age_months = (today - updated).days / 30.44
        res = {
            "id": src["id"],
            "loss": src["loss"],
            "publisher": src["publisher"],
            "core": bool(src.get("core", True)),
            "verify": src["verify"],
            "updated": src["updated"],
            "age_months": round(age_months, 1),
            "stored_value": src["value"],
            "observed_value": None,
            "value_used": src["value"],
            "status": "unverified",
            "message": "",
            "matched_text": "",
        }

        if src["verify"] == "manual":
            last = dt.date.fromisoformat(src.get("last_verified") or src["updated"])
            if (today - last).days > cadence:
                res["status"] = "manual_due"
                res["message"] = (
                    f"manual check due (last verified {last.isoformat()}); confirm the figure at {src['url']} "
                    f"then run --verify {src['id']}=<value>"
                )
            else:
                res["status"] = "ok_manual"
                res["message"] = f"manual check recorded {last.isoformat()}"
            results.append(res)
            continue

        try:
            if src["verify"] == "jina":
                if src["url"] not in jina_cache:
                    try:
                        jina_cache[src["url"]] = (jina_fetcher(src["url"]), None)
                    except Exception as exc:  # noqa: BLE001
                        jina_cache[src["url"]] = (None, str(exc)[:160])
                text, err = jina_cache[src["url"]]
            else:
                text, err = direct_texts.get(src["url"], (None, "not fetched"))
            if text is None:
                raise RuntimeError(err or "page fetch failed")
            value, _rng, snippet = extract_central(normalize(text), src["extract"])
        except Exception as exc:  # noqa: BLE001
            res["status"] = "unverified"
            res["message"] = f"could not verify automatically: {exc}"
            results.append(res)
            continue

        res["observed_value"] = value
        res["value_used"] = value
        res["matched_text"] = snippet
        change = pct_change(value, src["value"])
        if abs(change) <= SOURCE_TOLERANCE_PCT:
            res["status"] = "ok"
            res["message"] = f"observed {fmt_money(value)} (stored {fmt_money(src['value'])})"
        else:
            res["status"] = "changed"
            res["message"] = (
                f"source figure moved {change:+.1f}%: observed {fmt_money(value)}, stored {fmt_money(src['value'])}"
            )
        results.append(res)

    # Freshness and eligibility
    max_age = float(data["max_source_age_months"])
    for res in results:
        res["stale"] = res["age_months"] > max_age
        verified = res["status"] in ("ok", "changed", "ok_manual")
        res["eligible"] = bool(res["core"] and verified and not res["stale"])
        if verified and res["stale"] and res["core"]:
            res["message"] += f"; guide older than {int(max_age)} months, excluded from consensus"
    return results


def compute_consensus(data: dict, results: list[dict]) -> dict:
    step = int(data["rounding_usd"])
    drift = float(data["drift_threshold_pct"])
    out: dict[str, dict] = {}
    for loss, meta in data["types"].items():
        eligible = [r for r in results if r["loss"] == loss and r["eligible"]]
        values = [r["value_used"] for r in eligible]
        current = meta["value"]
        entry = {
            "label": meta["label"],
            "current_default": current,
            "sources_used": [r["id"] for r in eligible],
            "values": values,
            "median": None,
            "rounded": None,
            "delta_pct": 0.0,
            "status": "no_sources",
            "confidence": "Placeholder",
            "note": meta.get("note", ""),
        }
        if len(values) >= 2:
            median = float(statistics.median(values))
            rounded = round_to(median, step)
            delta = pct_change(rounded, current)
            if rounded == current:
                status = "ok"
            elif abs(delta) >= drift:
                status = "review"
            else:
                status = "update"
            entry.update(
                median=median,
                rounded=rounded,
                delta_pct=round(delta, 1),
                status=status,
                confidence="High" if len(values) >= 3 else "Medium",
            )
        elif len(values) == 1:
            entry["status"] = "insufficient_sources"
        else:
            entry["status"] = "placeholder" if current else "no_sources"
        out[loss] = entry
    return out


def figure_text(fig: dict, value: float | None = None, rng: list[int] | None = None, metric: str | None = None) -> str:
    v = value if value is not None else fig["value"]
    lo_hi = rng if rng is not None else fig.get("range")
    kind = metric or fig["metric"]
    if kind == "stated_average":
        txt = f"average {fmt_money(v)}"
        if lo_hi:
            txt += f" (range {fmt_money(lo_hi[0])}–{fmt_money(lo_hi[1])})"
        return txt
    if kind == "average_range_midpoint":
        return f"average range {fmt_money(lo_hi[0])}–{fmt_money(lo_hi[1])} (midpoint {fmt_money(v)})"
    if kind == "typical_range_midpoint":
        return f"typical range {fmt_money(lo_hi[0])}–{fmt_money(lo_hi[1])} (midpoint {fmt_money(v)})"
    if kind == "scenario_range_midpoint":
        return f"multi-room backup {fmt_money(lo_hi[0])}–{fmt_money(lo_hi[1])} (midpoint {fmt_money(v)})"
    return fmt_money(v)


# ---------------------------------------------------------------------------
# Persisting results
# ---------------------------------------------------------------------------
def apply_source_updates(data: dict, results: list[dict], today: dt.date) -> None:
    by_id = {s["id"]: s for s in data["sources"]}
    for r in results:
        src = by_id[r["id"]]
        if r["verify"] in ("direct", "jina") and r["status"] in ("ok", "changed"):
            val = r["observed_value"]
            src["value"] = int(round(val)) if abs(val - round(val)) < 0.01 else val
            src["last_verified"] = today.isoformat()


def apply_consensus(data: dict, consensus: dict, today: dt.date) -> list[tuple[str, int, int]]:
    changes: list[tuple[str, int, int]] = []
    for loss, c in consensus.items():
        if c["status"] in ("ok", "update", "review") and c["rounded"] is not None:
            old = data["types"][loss]["value"]
            if c["rounded"] != old:
                data["types"][loss]["value"] = c["rounded"]
                changes.append((loss, old, c["rounded"]))
            data["types"][loss]["confidence"] = c["confidence"]
    data["last_validated"] = today.isoformat()
    return changes


def build_table_html(data: dict, today: dt.date) -> tuple[str, str, str]:
    step = int(data["rounding_usd"])
    rows: list[str] = []
    for loss, meta in data["types"].items():
        sources = sorted(
            [s for s in data["sources"] if s["loss"] == loss and s.get("core", True)],
            key=lambda s: s["updated"],
            reverse=True,
        )
        parts = []
        vals = []
        for s in sources:
            parts.append(f"{s['publisher']} ({month_year(s['updated'])}): {figure_text(s)}.")
            vals.append(s["value"])
        if len(vals) >= 2:
            median = float(statistics.median(vals))
            summary = " ".join(parts)
            tail = (
                f" Median {fmt_money(median)} → rounded <strong>{fmt_money(meta['value'])}</strong>. "
                f"Confidence: {html.escape(meta['confidence'])}."
            )
            if meta.get("note"):
                tail += " " + html.escape(meta["note"])
            third = html.escape(summary) + tail
        elif vals:
            third = html.escape(" ".join(parts) + " Only one core guide qualifies, so no median is used; the default is a planning figure.") + (" " + html.escape(meta["note"]) if meta.get("note") else "")
        else:
            third = html.escape(meta.get("note") or "No published national average. Set your own.")
        rows.append(
            f'              <tr><td>{html.escape(meta["label"])}</td><td>{fmt_money(meta["value"])}</td><td>{third}</td></tr>'
        )

    last = dt.date.fromisoformat(data["last_validated"])
    cadence = int(data["review_cadence_days"])
    due = last + dt.timedelta(days=cadence)
    caption = (
        f"Last validated {long_date(last)} (next check due {long_date(due)}). "
        "Consensus is the median of each core guide's central estimate (Angi, HomeGuide, Fixr), "
        "using guides updated in the last 24 months, rounded to the nearest $500. "
        "Cross-check guides are not part of the median and are listed in docs/job-values-report.json."
    )
    note = (
        f"Starting job values are guide consensus figures, not your invoices. Replace each with your own average invoice. "
        f"Close rate and gross margin defaults are planning assumptions, not published benchmarks, so use your own numbers. "
        f"Automated re-check runs every {cadence} days; see scripts/validate_job_values.py and the "
        f'<a href="../docs/job-values-report.json">validation report</a>.'
    )
    return caption, "\n".join(rows), note


def apply_html(data: dict, today: dt.date) -> None:
    html_text = HTML_PATH.read_text(encoding="utf-8")

    def sub_options(match: re.Match) -> str:
        loss = match.group(2)
        value = data["types"].get(loss, {}).get("value", int(match.group(3)))
        return f"{match.group(1)}{value}{match.group(4)}"

    new_html, n = re.subn(r'(<option value="(\w+)" data-value=")(\d+)(")', sub_options, html_text)
    if n != len(data["types"]):
        raise SystemExit(f"Expected {len(data['types'])} loss-type options in index.html, found {n}")
    html_text = new_html

    caption, rows, note = build_table_html(data, today)
    replacements = [
        (CAPTION_START, CAPTION_END, "\n              " + html.escape(caption) + "\n            "),
        (ROWS_START, ROWS_END, "\n" + rows + "\n            "),
        (NOTE_START, NOTE_END, note),
    ]
    for start, end, content in replacements:
        pattern = re.escape(start) + r".*?" + re.escape(end)
        if not re.search(pattern, html_text, re.S):
            raise SystemExit(f"Marker pair missing in index.html: {start} ... {end}")
        html_text = re.sub(pattern, lambda _m: start + content + end, html_text, count=1, flags=re.S)

    HTML_PATH.write_text(html_text, encoding="utf-8")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def print_summary(data: dict, results: list[dict], consensus: dict, today: dt.date, applied: bool, changes) -> None:
    last = dt.date.fromisoformat(data["last_validated"])
    cadence = int(data["review_cadence_days"])
    due = last + dt.timedelta(days=cadence)
    print(f"\nJob values validation — {today.isoformat()}")
    print(f"Last validated {last.isoformat()} · next check due {due.isoformat()} · cadence {cadence} days")
    print(f"Rule: {data['consensus_rule']}\n")

    print("Sources")
    for r in results:
        tag = "core" if r["core"] else "cross"
        flag = "x" if r["eligible"] else " "
        print(f"  [{flag}] {r['id']:<24} {r['status']:<12} {tag:<5} {r['message']}")

    print("\nConsensus vs current defaults")
    for loss, c in consensus.items():
        label = c["label"]
        if c["rounded"] is not None:
            print(
                f"  {label:<20} median {fmt_money(c['median']):>9} -> {fmt_money(c['rounded']):>9} "
                f"| default {fmt_money(c['current_default']):>9} | {c['status']}"
                + (f" ({c['delta_pct']:+.1f}%)" if c["status"] == "ok" else "")
            )
        else:
            print(f"  {label:<20} {c['status']} | default {fmt_money(c['current_default'])}")

    if applied:
        if changes:
            print("\nApplied default changes: " + ", ".join(f"{l}: {fmt_money(o)} -> {fmt_money(n)}" for l, o, n in changes))
        else:
            print("\nApplied: no default changes were needed.")
        print("Updated job-values.json and roi-calculator/index.html.")
    else:
        print("\nDry run only. Add --apply to write source updates, defaults and the calculator table.")
    print(f"Report: {REPORT_PATH.relative_to(ROOT)}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--apply", action="store_true", help="write observations, consensus defaults and the calculator table")
    parser.add_argument("--verify", action="append", default=[], metavar="ID=VALUE", help="record a manual source check, e.g. --verify angi-water=3904")
    parser.add_argument("--skip-crosschecks", action="store_true", help="do not fetch guides that do not vote in the consensus")
    parser.add_argument("--json", action="store_true", help="print the report JSON instead of the summary")
    args = parser.parse_args(argv)

    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    today = TODAY

    # Manual verifications supplied on the command line
    manual_updates = []
    for item in args.verify:
        if "=" not in item:
            parser.error(f"--verify expects ID=VALUE, got {item!r}")
        sid, raw_val = item.split("=", 1)
        src = next((s for s in data["sources"] if s["id"] == sid), None)
        if src is None:
            parser.error(f"unknown source id: {sid}")
        val = int(parse_number(raw_val))
        src["value"] = val
        src["last_verified"] = today.isoformat()
        manual_updates.append((sid, val))

    sources_for_run = data
    if args.skip_crosschecks:
        sources_for_run = json.loads(json.dumps(data))
        sources_for_run["sources"] = [s for s in data["sources"] if s.get("core", True)]

    results = evaluate_sources(sources_for_run, today=today)
    consensus = compute_consensus(data, results)
    changes: list[tuple[str, int, int]] = []
    applied = False

    if args.apply:
        apply_source_updates(data, results, today)
        changes = apply_consensus(data, consensus, today)
        DATA_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        apply_html(data, today)
        applied = True
    elif manual_updates:
        DATA_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Report
    report = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "today": today.isoformat(),
        "last_validated": data["last_validated"],
        "review_cadence_days": data["review_cadence_days"],
        "consensus_rule": data["consensus_rule"],
        "applied": applied,
        "manual_updates": [{"id": i, "value": v} for i, v in manual_updates],
        "default_changes_applied": [{"loss": l, "from": o, "to": n} for l, o, n in changes],
        "sources": results,
        "consensus": consensus,
    }
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Attention list
    attention: list[str] = []
    last = dt.date.fromisoformat(data["last_validated"])
    if (today - last).days > int(data["review_cadence_days"]):
        attention.append(f"review date passed (last validated {last.isoformat()})")
    for r in results:
        if not r["core"]:
            continue
        if r["status"] == "unverified":
            attention.append(f"core source unverified: {r['id']}")
        elif r["status"] == "manual_due":
            attention.append(f"manual check due: {r['id']}")
        elif r["status"] == "changed" and not args.apply:
            attention.append(f"source figure changed: {r['id']}")
    for loss, c in consensus.items():
        if c["status"] in ("review", "insufficient_sources") and not (args.apply and c["status"] != "insufficient_sources"):
            attention.append(f"{loss}: consensus {c['status']}")

    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print_summary(data, results, consensus, today, applied, changes)
        if attention:
            print("\nNeeds attention:")
            for item in attention:
                print("  - " + item)
        else:
            print("\nAll core guides verified and the defaults match the consensus.")

    return 1 if attention else 0


if __name__ == "__main__":
    sys.exit(main())
