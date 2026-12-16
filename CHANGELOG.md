# Changelog

## 0.1.0 — 2026-12-15

- First release: convert a date/time between time zones in the terminal,
  with the shift explained plainly — UTC offset, hours moved, calendar
  day change (+1 day / -1 day), weekday in English or Indonesian.
- Indonesian-friendly defaults: source `Asia/Jakarta` (WIB), targets
  WIB/WITA/WIT; aliases `WIB`/`WITA`/`WIT`/`UTC`/`GMT` accepted anywhere
  a zone name is.
- Daylight-saving honesty: warns (exit 1) when the source wall-clock time
  does not exist (spring-forward gap) or happens twice (fall-back fold,
  `--fold` picks the occurrence), instead of silently converting it.
- Input as `YYYY-MM-DD HH:MM`, `YYYY-MM-DD`, `HH:MM` (today), `--now`,
  or ISO with offset/`Z`; `--list [filter]` to find zone names, with a
  "did you mean" suggestion for typos.
- English and Indonesian reports (`--lang id`), `--json` output,
  CI-friendly exit codes (0 ok, 1 warning, 2 usage/unknown zone).
  Zero dependencies (stdlib `zoneinfo`); a clear `pip install tzdata`
  hint when the system has no time zone database.
