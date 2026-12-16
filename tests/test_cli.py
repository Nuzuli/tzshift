"""CLI tests: output shape, languages, JSON, exit codes."""

from __future__ import annotations

import json

import pytest

from tzshift.cli import main


def test_basic_conversion(capsys):
    assert main(["2026-12-15 19:00"]) == 0
    out = capsys.readouterr().out
    assert "Asia/Jakarta (WIB, UTC+07:00)" in out
    assert "Asia/Makassar (WITA, UTC+08:00)" in out
    assert "Asia/Jayapura (WIT, UTC+09:00)" in out
    assert "[+2h, same day]" in out


def test_from_and_repeatable_to(capsys):
    code = main([
        "2026-12-15 19:00", "--from", "WIB",
        "--to", "Asia/Tokyo", "--to", "UTC",
    ])
    assert code == 0
    out = capsys.readouterr().out
    assert "21:00  Asia/Tokyo" in out
    assert "12:00  UTC" in out


def test_indonesian_report(capsys):
    assert main(["2026-12-15 23:30", "--to", "WIT", "--lang", "id"]) == 0
    out = capsys.readouterr().out
    assert "Sel 2026-12-15 23:30" in out  # Selasa
    assert "Rab 2026-12-16 01:30" in out  # Rabu, next day
    assert "[+2h, +1 hari]" in out


def test_json_output(capsys):
    assert main(["2026-12-15 19:00", "--to", "WIT", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["source"]["zone"] == "Asia/Jakarta"
    assert data["source"]["label"] == "WIB"
    assert data["source_status"] == "ok"
    target = data["targets"][0]
    assert target["zone"] == "Asia/Jayapura"
    assert target["datetime"].startswith("2026-12-15T21:00")
    assert target["shift_hours"] == 2.0
    assert target["day_shift"] == 0
    assert data["warnings"] == []


def test_now_mode_runs(capsys):
    assert main(["--now", "--to", "UTC"]) == 0
    assert "UTC" in capsys.readouterr().out


def test_no_args_means_now(capsys):
    assert main([]) == 0
    assert "Asia/Jakarta" in capsys.readouterr().out


def test_list_filter(capsys):
    assert main(["--list", "jakarta"]) == 0
    out = capsys.readouterr().out
    assert "Asia/Jakarta" in out


def test_list_no_match_exit_1(capsys):
    assert main(["--list", "zzz-no-such-zone"]) == 1
    assert "no time zone matches" in capsys.readouterr().err


def test_list_json(capsys):
    assert main(["--list", "tokyo", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["zones"] == ["Asia/Tokyo"]


def test_unknown_zone_exit_2(capsys):
    assert main(["2026-12-15 19:00", "--to", "Nowhere/Special"]) == 2
    assert "unknown time zone" in capsys.readouterr().err


def test_bad_datetime_exit_2(capsys):
    assert main(["kemarin sore"]) == 2
    assert "cannot parse" in capsys.readouterr().err


def test_nonexistent_time_exit_1_with_warning(capsys):
    code = main([
        "2026-03-08 02:30", "--from", "America/New_York", "--to", "UTC",
    ])
    assert code == 1
    out = capsys.readouterr().out
    assert "WARNING nonexistent-time" in out


def test_ambiguous_time_warning_indonesian(capsys):
    code = main([
        "2026-11-01 01:30", "--from", "America/New_York",
        "--to", "UTC", "--lang", "id",
    ])
    assert code == 1
    out = capsys.readouterr().out
    assert "PERINGATAN ambiguous-time" in out
    assert "terjadi dua kali" in out


def test_when_and_now_conflict():
    with pytest.raises(SystemExit) as excinfo:
        main(["2026-12-15 19:00", "--now"])
    assert excinfo.value.code == 2


def test_version(capsys):
    with pytest.raises(SystemExit) as excinfo:
        main(["--version"])
    assert excinfo.value.code == 0
    assert "tzshift 0.1.0" in capsys.readouterr().out
