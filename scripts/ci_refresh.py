#!/usr/bin/env python3
"""CI wrapper for scripts/validate_job_values.py (used by the Validate job values workflow).

Runs the validator with --apply --json, then classifies the run:

  clean      every core guide verified and the defaults recomputed. Writes the PR title,
             branch name and body, and the validator report.
  manual_due one or more Angi figures need a human check. Nothing is applied.
  attention  a core guide could not be verified, or a loss type has fewer than two
             eligible core guides. Nothing is applied.

Only a clean run exits 0. The workflow uses the written files to open the pull request.

Usage:
    python3 scripts/ci_refresh.py --out-dir "$RUNNER_TEMP/job-values-ci" \
        --angi-water "" --angi-fire "" --angi-mold "" --angi-storm ""
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VALIDATOR = ROOT / "scripts" / "validate_job_values.py"
MANUAL = [
    ("angi-water", "angi_water"),
    ("angi-fire", "angi_fire"),
    ("angi-mold", "angi_mold"),
    ("angi-storm", "angi_storm"),
]


def money(value) -> str:
    return f"${value:,.0f}"


def build_verify_args(raw: dict[str, str]) -> list[str]:
    """Turn the four optional Angi inputs into --verify arguments. All four or none."""
    supplied = {key: (raw.get(key) or "").strip() for key in raw}
    filled = {key: value for key, value in supplied.items() if value}
    if not filled:
        return []
    missing = [sid for sid, key in MANUAL if key not in filled]
    if missing:
        raise SystemExit(
            "Provide all four Angi values or none. Missing: " + ", ".join(missing)
        )
    args: list[str] = []
    for sid, key in MANUAL:
        cleaned = filled[key].replace("$", "").replace(",", "").strip()
        if not cleaned.isdigit() or int(cleaned) <= 0:
            raise SystemExit(f"Invalid Angi value for {key}: {filled[key]!r} (expected a positive number)")
        args += ["--verify", f"{sid}={int(cleaned)}"]
    return args


def value_text(value) -> str:
    if value is None:
        return "-"
    if isinstance(value, float) and not value.is_integer():
        return f"{value:,.2f}"
    return f"{int(value):,}"


def build_body(report: dict) -> str:
    today = report["today"]
    consensus = report["consensus"]
    sources = report["sources"]
    changes = report["default_changes_applied"]
    manual_updates = report.get("manual_updates", [])

    if changes:
        change_text = ", ".join(
            f"{consensus[c['loss']]['label']} {money(c['from'])} -> {money(c['to'])}" for c in changes
        )
    else:
        change_text = "none (all defaults already match the consensus)"

    lines: list[str] = []
    lines.append(f"## Job values validation - {today}")
    lines.append("")
    lines.append("Automated quarterly check of the ROI calculator's starting job values.")
    lines.append("")
    lines.append(f"- Defaults changed: **{change_text}**")
    if manual_updates:
        lines.append(
            "- Manual Angi values supplied in this run: "
            + ", ".join(f"{m['id']} = {money(m['value'])}" for m in manual_updates)
        )
    else:
        lines.append("- Manual Angi values supplied in this run: none (stored Angi figures were checked recently)")
    lines.append(f"- Validation date written to `job-values.json` and the calculator caption: **{today}**")
    lines.append("")
    lines.append("### Consensus vs current defaults")
    lines.append("")
    lines.append("| Loss type | Consensus median | Rounded | Default before | Delta | Status | Eligible core guides |")
    lines.append("|---|---|---|---|---|---|---|")
    for loss, c in consensus.items():
        lines.append(
            "| {label} | {median} | {rounded} | {before} | {delta} | {status} | {guides} |".format(
                label=c["label"],
                median=money(c["median"]) if c["median"] is not None else "-",
                rounded=money(c["rounded"]) if c["rounded"] is not None else "-",
                before=money(c["current_default"]) if c["current_default"] else "-",
                delta=f"{c['delta_pct']:+.1f}%" if c["median"] is not None else "-",
                status=c["status"],
                guides=", ".join(c["sources_used"]) or "-",
            )
        )
    lines.append("")
    lines.append("### Core guides")
    lines.append("")
    lines.append("| Source | Check | Guide updated | Value used | Status |")
    lines.append("|---|---|---|---|---|")
    core = [s for s in sources if s["core"]]
    for s in core:
        lines.append(
            f"| {s['id']} | {s['verify']} | {s['updated']} | {value_text(s['value_used'])} | {s['status']} |"
        )
    notes = [s for s in core if s["status"] != "ok"]
    if notes:
        lines.append("")
        lines.append("Core guide notes:")
        lines.append("")
        for s in notes:
            lines.append(f"- **{s['id']}** ({s['status']}): {s['message']}")
    lines.append("")
    lines.append("### Cross-check guides (not part of the median)")
    lines.append("")
    cross_notes = [s for s in sources if not s["core"] and s["status"] != "ok"]
    if cross_notes:
        for s in cross_notes:
            lines.append(f"- **{s['id']}** ({s['status']}): {s['message']}")
    else:
        lines.append("All cross-check guides fetched and were within tolerance.")
    lines.append("")
    lines.append("### Review before merging")
    lines.append("")
    lines.append("- Check the source notes above against `docs/job-values-report.json` and the diff.")
    lines.append("- Angi figures are never fetched by code: they come from a person checking the Angi pages and are recorded with `--verify` only after that check.")
    lines.append("- Merging updates this repository only. After merge, copy `roi-calculator/index.html`, `roi-calculator/job-values.json` and `docs/job-values-report.json` to the live site and deploy.")
    lines.append("")
    return "\n".join(lines)


def write(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out-dir", required=True)
    for _, key in MANUAL:
        parser.add_argument("--" + key.replace("_", "-"), dest=key, default="")
    args = parser.parse_args(argv)

    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)

    try:
        verify = build_verify_args({key: getattr(args, key) for _, key in MANUAL})
    except SystemExit as exc:
        write(out / "result.txt", "attention\n")
        write(out / "reason.txt", str(exc) + "\n")
        print(exc, file=sys.stderr)
        return 1

    cmd = [sys.executable, str(VALIDATOR), *verify, "--apply", "--json"]
    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    write(out / "validator.log", proc.stdout + "\n--- stderr ---\n" + proc.stderr)

    try:
        report = json.loads(proc.stdout)
    except json.JSONDecodeError:
        reason = f"validator did not return JSON (exit {proc.returncode}); see the workflow log"
        write(out / "result.txt", "attention\n")
        write(out / "reason.txt", reason + "\n")
        print(reason, file=sys.stderr)
        print(proc.stdout[-2000:], file=sys.stderr)
        print(proc.stderr[-2000:], file=sys.stderr)
        return 1

    write(out / "report.json", json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    sources = report["sources"]
    consensus = report["consensus"]
    manual_due = [s["id"] for s in sources if s["status"] == "manual_due"]
    unverified_core = [s for s in sources if s["core"] and s["status"] == "unverified"]
    insufficient = [loss for loss, c in consensus.items() if c["status"] == "insufficient_sources"]

    if manual_due:
        reason = (
            "Manual Angi check due for: " + ", ".join(manual_due) + ". "
            "Open each Angi page, confirm the current average, then run this workflow from the "
            "Actions tab (Run workflow) with all four values angi_water, angi_fire, angi_mold and "
            "angi_storm filled in. No files were changed."
        )
        write(out / "result.txt", "manual_due\n")
        write(out / "reason.txt", reason + "\n")
        print(reason)
        return 1

    if unverified_core or insufficient or proc.returncode != 0:
        lines = []
        for s in unverified_core:
            lines.append(f"core guide could not be verified: {s['id']} ({s['message']})")
        for loss in insufficient:
            lines.append(f"{consensus[loss]['label']}: fewer than two eligible core guides, consensus not applied")
        if not lines:
            lines.append(f"validator exited {proc.returncode}; see the workflow log")
        reason = "Job values need attention: " + "; ".join(lines) + ". No files were changed."
        write(out / "result.txt", "attention\n")
        write(out / "reason.txt", reason + "\n")
        print(reason)
        return 1

    today = report["today"]
    changes = report["default_changes_applied"]
    if changes:
        parts = [
            f"{consensus[c['loss']]['label']} {money(c['from'])} -> {money(c['to'])}" for c in changes
        ]
        title = "Refresh job values: " + "; ".join(parts) + f" ({today})"
    else:
        title = f"Refresh job values: all core guides verified ({today})"
    write(out / "result.txt", "clean\n")
    write(out / "title.txt", title + "\n")
    write(out / "branch.txt", f"job-values/{today}\n")
    write(out / "body.md", build_body(report))
    print(title)
    print("Core guides verified, consensus recomputed. PR files written to", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
