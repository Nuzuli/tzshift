"""Core conversion tests: aliases, shifts, day changes, DST edges."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from tzshift.core import (
    TzshiftError,
    classify_wall_time,
    convert,
    day_shift_text,
    format_offset,
    format_shift,
    list_zones,
    parse_moment,
    resolve_zone,
)


def test_defaults_are_indonesian_zones():
    report = convert("2026-12-15 19:00")
    assert report.source.zone == "Asia/Jakarta"
    assert [t.zone for t in report.targets] == [
        "Asia/Jakarta", "Asia/Makassar", "Asia/Jayapura",
    ]
    assert [t.moment.hour for t in report.targets] == [19, 20, 21]
    assert report.warnings == []


def test_aliases_wib_wita_wit():
    report = convert("2026-12-15 19:00", source="WIB", targets=["WITA", "WIT"])
    assert report.source.label == "WIB"
    assert [(t.label, t.moment.hour) for t in report.targets] == [
        ("WITA", 20), ("WIT", 21),
    ]


def test_aliases_are_case_insensitive():
    name, _ = resolve_zone("wita")
    assert name == "Asia/Makassar"


def test_utc_alias():
    report = convert("2026-12-15 19:00", source="WIB", targets=["UTC"])
    target = report.targets[0]
    assert target.zone == "UTC"
    assert target.moment.hour == 12
    assert target.shift_hours == -7.0


def test_offsets_and_labels():
    report = convert("2026-12-15 19:00")
    assert [t.offset_text for t in report.targets] == [
        "UTC+07:00", "UTC+08:00", "UTC+09:00",
    ]
    assert [t.label for t in report.targets] == ["WIB", "WITA", "WIT"]


def test_day_shift_forward():
    # 23:30 WIB is already tomorrow in Jayapura.
    report = convert("2026-12-15 23:30", targets=["WIT"])
    target = report.targets[0]
    assert target.moment.day == 16
    assert target.day_shift == 1


def test_day_shift_backward():
    # 01:00 WIB is still yesterday in UTC.
    report = convert("2026-12-15 01:00", targets=["UTC"])
    target = report.targets[0]
    assert target.moment.day == 14
    assert target.day_shift == -1


def test_half_hour_zone():
    # Kolkata is UTC+05:30, so 19:00 WIB -> 17:30 there.
    report = convert("2026-12-15 19:00", targets=["Asia/Kolkata"])
    target = report.targets[0]
    assert (target.moment.hour, target.moment.minute) == (17, 30)
    assert target.offset_hours == 5.5
    assert target.shift_hours == -1.5


def test_now_mode_uses_injected_now(fixed_now):
    report = convert(None, now=fixed_now)
    assert report.source.moment.hour == 19  # 12:00 UTC = 19:00 WIB
    assert [t.moment.hour for t in report.targets] == [19, 20, 21]


def test_time_only_means_today_in_source_zone(fixed_now):
    report = convert("09:30", targets=["WIT"], now=fixed_now)
    assert report.source.moment.date().isoformat() == "2026-12-15"
    assert report.targets[0].moment.hour == 11


def test_date_only_means_midnight():
    report = convert("2026-12-15", targets=["UTC"])
    assert report.source.moment.hour == 0
    assert report.targets[0].moment.hour == 17
    assert report.targets[0].day_shift == -1


def test_iso_t_separator_and_seconds():
    report = convert("2026-12-15T19:00:30", targets=["WITA"])
    assert report.targets[0].moment.second == 30
    assert report.targets[0].moment.hour == 20


def test_input_with_offset_defines_instant():
    report = convert("2026-12-15T12:00:00+00:00", targets=["WIB"])
    assert report.targets[0].moment.hour == 19
    assert [w.code for w in report.warnings] == ["offset-in-input"]


def test_input_with_z_suffix():
    report = convert("2026-12-15T12:00Z", targets=["WIB"])
    assert report.targets[0].moment.hour == 19


def test_unknown_zone_suggests_city():
    with pytest.raises(TzshiftError, match="Asia/Jakarta"):
        resolve_zone("jakarta")


def test_unknown_zone_no_suggestion_still_clear():
    with pytest.raises(TzshiftError, match="unknown time zone"):
        resolve_zone("Nowhere/Special")


def test_bad_datetime_is_clear_error():
    with pytest.raises(TzshiftError, match="cannot parse"):
        convert("next tuesday-ish")


def test_bad_time_only_is_clear_error():
    with pytest.raises(TzshiftError, match="invalid time"):
        parse_moment("25:99", timezone.utc)


def test_nonexistent_dst_time_warns():
    # US spring forward 2026: 2026-03-08 02:30 never happens in New York.
    report = convert(
        "2026-03-08 02:30", source="America/New_York", targets=["UTC"],
    )
    assert report.source_status == "nonexistent"
    assert [w.code for w in report.warnings] == ["nonexistent-time"]
    assert "does not exist" in report.warnings[0].message("en")
    assert "tidak ada" in report.warnings[0].message("id")


def test_ambiguous_dst_time_warns_and_fold_selects():
    # US fall back 2026: 2026-11-01 01:30 happens twice in New York.
    first = convert(
        "2026-11-01 01:30", source="America/New_York", targets=["UTC"], fold=0,
    )
    second = convert(
        "2026-11-01 01:30", source="America/New_York", targets=["UTC"], fold=1,
    )
    assert first.source_status == "ambiguous"
    assert first.source.offset_hours == -4.0  # EDT, first occurrence
    assert second.source.offset_hours == -5.0  # EST, second occurrence
    assert first.targets[0].moment.hour == 5
    assert second.targets[0].moment.hour == 6
    assert "happens twice" in first.warnings[0].message("en")


def test_classify_normal_time_ok():
    _, tz = resolve_zone("America/New_York")
    assert classify_wall_time(datetime(2026, 12, 15, 12, 0), tz) == "ok"
    _, jakarta = resolve_zone("Asia/Jakarta")
    assert classify_wall_time(datetime(2026, 3, 8, 2, 30), jakarta) == "ok"


def test_list_zones_filter():
    zones = list_zones("tokyo")
    assert "Asia/Tokyo" in zones
    assert all("tokyo" in z.lower() for z in zones)


def test_list_zones_alias_filter():
    zones = list_zones("wib")
    assert any(z.startswith("WIB (Asia/Jakarta)") for z in zones)


def test_list_zones_all():
    zones = list_zones()
    assert "Asia/Jakarta" in zones
    assert len(zones) > 100


def test_format_offset():
    assert format_offset(timedelta(hours=7)) == "UTC+07:00"
    assert format_offset(timedelta(hours=-3.5)) == "UTC-03:30"
    assert format_offset(timedelta(0)) == "UTC+00:00"


def test_format_shift():
    assert format_shift(1.0) == "+1h"
    assert format_shift(-7.0) == "-7h"
    assert format_shift(-1.5) == "-1h30m"
    assert format_shift(0.75) == "+45m"
    assert format_shift(0) == "same time"
    assert format_shift(0, "id") == "jam sama"


def test_day_shift_text_both_languages():
    assert day_shift_text(0) == "same day"
    assert day_shift_text(1) == "+1 day"
    assert day_shift_text(-1) == "-1 day"
    assert day_shift_text(0, "id") == "hari yang sama"
    assert day_shift_text(1, "id") == "+1 hari"
