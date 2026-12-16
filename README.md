# tzshift

Convert a date/time between time zones in your terminal, with the shift
explained plainly: UTC offset, how many hours the clock moves, whether the
calendar day changes, and a warning when the source time **does not exist**
or **happens twice** around a daylight-saving jump. Zero dependencies
(standard library `zoneinfo`), fully offline.

Defaults suit Indonesia: source `Asia/Jakarta` (WIB), targets WIB/WITA/WIT.

```bash
pip install tzshift-py
tzshift "2026-12-15 19:00"                    # WIB -> WIB/WITA/WIT
tzshift "2026-12-15 19:00" --to Asia/Tokyo --to UTC
tzshift "19:00" --from WIT --to WIB           # today, Jayapura -> Jakarta
tzshift --now --to America/New_York           # right now, elsewhere
tzshift "2026-12-15 19:00" --lang id          # report in Indonesian
tzshift "2026-12-15 19:00" --json             # machine-readable, for CI
tzshift --list tokyo                          # find zone names
```

## Example

Scheduling a 19:00 WIB call with people in Makassar, Jayapura, Tokyo and
on UTC:

```console
$ tzshift "2026-12-15 19:00" --to WITA --to WIT --to Asia/Tokyo --to UTC
Tue 2026-12-15 19:00  Asia/Jakarta (WIB, UTC+07:00)
  -> Tue 2026-12-15 20:00  Asia/Makassar (WITA, UTC+08:00)  [+1h, same day]
  -> Tue 2026-12-15 21:00  Asia/Jayapura (WIT, UTC+09:00)  [+2h, same day]
  -> Tue 2026-12-15 21:00  Asia/Tokyo (UTC+09:00) JST  [+2h, same day]
  -> Tue 2026-12-15 12:00  UTC (UTC+00:00)  [-7h, same day]
```

Late at night the day change is the part that bites — shown explicitly,
here in Indonesian (`--lang id`) with the default targets:

```console
$ tzshift "2026-12-15 23:30" --lang id
Sel 2026-12-15 23:30  Asia/Jakarta (WIB, UTC+07:00)
  -> Sel 2026-12-15 23:30  Asia/Jakarta (WIB, UTC+07:00)  [jam sama, hari yang sama]
  -> Rab 2026-12-16 00:30  Asia/Makassar (WITA, UTC+08:00)  [+1h, +1 hari]
  -> Rab 2026-12-16 01:30  Asia/Jayapura (WIT, UTC+09:00)  [+2h, +1 hari]
```

And the daylight-saving trap: 02:30 on 2026-03-08 never happens in
New York, because clocks jump from 02:00 to 03:00. tzshift says so
(exit code 1) instead of silently converting a fictional time:

```console
$ tzshift "2026-03-08 02:30" --from America/New_York --to UTC
Sun 2026-03-08 02:30  America/New_York (UTC-05:00) EST
  -> Sun 2026-03-08 07:30  UTC (UTC+00:00)  [+5h, same day]

WARNING nonexistent-time: 2026-03-08 02:30 does not exist in America/New_York: clocks jump forward over it (daylight saving). Converted using the offset from before the jump -- double-check the intended time.
```

The mirror case — a time that happens **twice** when clocks fall back —
also warns, and `--fold 1` picks the second occurrence.

As JSON:

```console
$ tzshift "2026-12-15 19:00" --to WIT --json
{
  "source": {
    "zone": "Asia/Jakarta",
    "label": "WIB",
    "abbrev": "WIB",
    "datetime": "2026-12-15T19:00:00+07:00",
    "utc_offset": "UTC+07:00",
    "offset_hours": 7.0,
    "shift_hours": 0.0,
    "day_shift": 0
  },
  "source_status": "ok",
  "targets": [
    {
      "zone": "Asia/Jayapura",
      "label": "WIT",
      "abbrev": "WIT",
      "datetime": "2026-12-15T21:00:00+09:00",
      "utc_offset": "UTC+09:00",
      "offset_hours": 9.0,
      "shift_hours": 2.0,
      "day_shift": 0
    }
  ],
  "warnings": []
}
```

## Input formats

| Input | Meaning |
|---|---|
| `"2026-12-15 19:00"` / `"2026-12-15T19:00:30"` | wall-clock time in the `--from` zone |
| `"2026-12-15"` | midnight in the `--from` zone |
| `"19:00"` | today in the `--from` zone |
| *(nothing)* or `--now` | the current moment |
| `"2026-12-15T12:00Z"`, `"2026-12-15T19:00+07:00"` | carries its own offset; `--from` is ignored (with a warning) |

Zones are IANA names (`Asia/Jakarta`, `America/New_York`, …) plus the
aliases `WIB`, `WITA`, `WIT`, `UTC`, `GMT` (case-insensitive). Find names
with `tzshift --list [filter]`. A typo gets a suggestion:
`--to jakarta` → *"unknown time zone 'jakarta'. Did you mean
'Asia/Jakarta'?"*

> **No time zone database?** On some systems (notably Windows) Python has
> no tz database and zone names cannot be resolved. tzshift detects this
> and tells you the fix: `pip install tzdata`. That package is only the
> database; tzshift itself has zero dependencies.

## Exit codes

| Code | Meaning |
|---|---|
| `0` | Converted cleanly (or `--list` found matches) |
| `1` | Warning: source time nonexistent/ambiguous, offset in input, or `--list` found nothing |
| `2` | Usage error, unparseable date/time, or unknown zone |

## Python API

```python
from tzshift import convert

report = convert("2026-12-15 19:00", source="WIB", targets=["WIT", "UTC"])
for target in report.targets:
    print(target.zone, target.moment, target.shift_hours, target.day_shift)
print(report.source_status, [w.code for w in report.warnings])
```

`convert(None)` means right now; pass `now=<aware datetime>` to pin it
(useful in tests), and `fold=1` for the second occurrence of an ambiguous
time.

## License

MIT — Zainal Nuzuli
