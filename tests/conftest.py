"""Shared fixtures: a fixed 'now' so conversions are deterministic."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

# Tue 2026-12-15 12:00 UTC = 19:00 WIB the same day.
FIXED_NOW = datetime(2026, 12, 15, 12, 0, tzinfo=timezone.utc)


@pytest.fixture
def fixed_now() -> datetime:
    return FIXED_NOW
