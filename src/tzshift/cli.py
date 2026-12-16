"""Command-line interface for tzshift."""

from __future__ import annotations

import argparse
import json
import sys

from tzshift import __version__
from tzshift.core import (
    Conversion,
    Report,
    TzshiftError,
    convert,
    day_shift_text,
    format_shift,
    list_zones,
    weekday_text,
)


def _row(conv: Conversion, lang: str, *, source: bool = False) -> str:
    moment = conv.moment
    stamp = f"{weekday_text(moment, lang)} {moment:%Y-%m-%d %H:%M}"
    if moment.second:
        stamp += f":{moment:%S}"
    label = f"{conv.label}, " if conv.label else ""
    show_abbrev = conv.abbrev and conv.abbrev not in (conv.label, conv.zone)
    abbrev = f" {conv.abbrev}" if show_abbrev else ""
    line = f"{stamp}  {conv.zone} ({label}{conv.offset_text}){abbrev}"
    if source:
        return line
    shift = format_shift(conv.shift_hours, lang)
    return f"  -> {line}  [{shift}, {day_shift_text(conv.day_shift, lang)}]"


def _print_human(report: Report, lang: str) -> None:
    print(_row(report.source, lang, source=True))
    for target in report.targets:
        print(_row(target, lang))
    for warning in report.warnings:
        mark = "PERINGATAN" if lang == "id" else "WARNING"
        print(f"\n{mark} {warning.code}: {warning.message(lang)}")


def _as_json(report: Report, lang: str) -> dict[str, object]:
    def entry(conv: Conversion) -> dict[str, object]:
        return {
            "zone": conv.zone,
            "label": conv.label,
            "abbrev": conv.abbrev or None,
            "datetime": conv.moment.isoformat(),
            "utc_offset": conv.offset_text,
            "offset_hours": conv.offset_hours,
            "shift_hours": conv.shift_hours,
            "day_shift": conv.day_shift,
        }

    return {
        "source": entry(report.source),
        "source_status": report.source_status,
        "targets": [entry(t) for t in report.targets],
        "warnings": [
            {"code": w.code, "message": w.message(lang)} for w in report.warnings
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="tzshift",
        description="Convert a date/time between time zones and explain the "
        "shift plainly: UTC offset, hours moved, day change, and a warning "
        "when the source time does not exist or happens twice (daylight "
        "saving). Defaults suit Indonesia: --from Asia/Jakarta (WIB), "
        "targets WIB/WITA/WIT. Exit codes: 0 = ok, 1 = warning "
        "(nonexistent/ambiguous time, or --list found nothing), "
        "2 = usage error or unknown zone.",
    )
    parser.add_argument(
        "when", nargs="?", metavar="WHEN",
        help="'YYYY-MM-DD HH:MM', 'YYYY-MM-DD', or 'HH:MM' for today "
        "in the source zone (default: right now)",
    )
    parser.add_argument(
        "--from", dest="source", metavar="ZONE", default="Asia/Jakarta",
        help="source zone: IANA name (Asia/Jakarta) or alias "
        "WIB/WITA/WIT/UTC (default: Asia/Jakarta)",
    )
    parser.add_argument(
        "--to", dest="targets", metavar="ZONE", action="append",
        help="target zone, repeatable (default: Asia/Jakarta, "
        "Asia/Makassar, Asia/Jayapura)",
    )
    parser.add_argument(
        "--now", action="store_true",
        help="convert the current moment (same as giving no WHEN)",
    )
    parser.add_argument(
        "--fold", type=int, choices=[0, 1], default=0,
        help="for a time that happens twice (clocks fall back): "
        "0 = first occurrence (default), 1 = second",
    )
    parser.add_argument(
        "--list", dest="list_filter", metavar="FILTER", nargs="?", const="",
        help="list time zone names, optionally only those containing FILTER "
        "(e.g. --list asia, --list tokyo)",
    )
    parser.add_argument(
        "--lang", choices=["en", "id"], default="en",
        help="report language: English (en) or Indonesian (id)",
    )
    parser.add_argument("--json", action="store_true", help="print the report as JSON")
    parser.add_argument("--version", action="version", version=f"tzshift {__version__}")
    args = parser.parse_args(argv)

    if args.when and args.now:
        parser.error("give either WHEN or --now, not both")
    if args.list_filter is not None and (args.when or args.now or args.targets):
        parser.error("--list cannot be combined with a conversion")

    try:
        if args.list_filter is not None:
            zones = list_zones(args.list_filter or None)
            if args.json:
                print(json.dumps({"zones": zones}, indent=2, ensure_ascii=False))
            elif zones:
                print("\n".join(zones))
            else:
                print(
                    f"tzshift: no time zone matches {args.list_filter!r}",
                    file=sys.stderr,
                )
                return 1
            return 0 if zones else 1

        report = convert(
            None if args.now else args.when,
            source=args.source,
            targets=args.targets,
            fold=args.fold,
        )
    except TzshiftError as exc:
        print(f"tzshift: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(_as_json(report, args.lang), indent=2, ensure_ascii=False))
    else:
        _print_human(report, args.lang)
    return 1 if report.warnings else 0


if __name__ == "__main__":
    raise SystemExit(main())
