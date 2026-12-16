"""Core conversion for tzshift: move a date/time between time zones.

Zero dependencies: everything here is the standard library ``zoneinfo``
module. The interesting part is not the arithmetic, it is explaining the
result plainly -- UTC offset, how many hours the clock moves, whether the
calendar day changes, and whether the source wall-clock time actually
exists (it may not, around a daylight-saving jump).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone, tzinfo
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError, available_timezones

# Friendly aliases. Indonesian zones first: WIB/WITA/WIT are what people
# actually type when scheduling across the archipelago.
ALIASES: dict[str, str] = {
    "WIB": "Asia/Jakarta",
    "WITA": "Asia/Makassar",
    "WIT": "Asia/Jayapura",
    "UTC": "UTC",
    "GMT": "UTC",
}

DEFAULT_SOURCE = "Asia/Jakarta"
DEFAULT_TARGETS = ("Asia/Jakarta", "Asia/Makassar", "Asia/Jayapura")

# Reverse lookup so reports can label Asia/Jakarta as (WIB, UTC+07:00).
_ZONE_LABELS = {"Asia/Jakarta": "WIB", "Asia/Makassar": "WITA", "Asia/Jayapura": "WIT"}

_WEEKDAYS = {
    "en": ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"),
    "id": ("Sen", "Sel", "Rab", "Kam", "Jum", "Sab", "Min"),
}

_TIME_ONLY = re.compile(r"^(\d{1,2}):(\d{2})(?::(\d{2}))?$")
_DATE_ONLY = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class TzshiftError(ValueError):
    """A user-facing problem: unknown zone, bad date/time, missing tzdata."""


@dataclass
class Warning_:
    code: str
    message_en: str
    message_id: str

    def message(self, lang: str) -> str:
        return self.message_id if lang == "id" else self.message_en


@dataclass
class Conversion:
    zone: str  # canonical IANA name, e.g. "Asia/Jakarta"
    label: str | None  # "WIB" etc. when the zone has a friendly label
    moment: datetime  # aware datetime in this zone
    offset_hours: float  # UTC offset at this moment, e.g. 7.0, -3.5
    shift_hours: float  # clock difference vs. the source, e.g. +1.0
    day_shift: int  # calendar days vs. the source date: -1, 0, +1, ...

    @property
    def offset_text(self) -> str:
        return format_offset(self.moment.utcoffset() or timedelta(0))

    @property
    def abbrev(self) -> str:
        return self.moment.tzname() or ""


@dataclass
class Report:
    source: Conversion
    targets: list[Conversion] = field(default_factory=list)
    warnings: list[Warning_] = field(default_factory=list)
    # "ok", "nonexistent" (spring-forward gap) or "ambiguous" (fall-back fold)
    source_status: str = "ok"


def format_offset(offset: timedelta) -> str:
    """timedelta(hours=7) -> 'UTC+07:00'; timedelta(hours=-3.5) -> 'UTC-03:30'."""
    total_minutes = int(offset.total_seconds()) // 60
    sign = "+" if total_minutes >= 0 else "-"
    hours, minutes = divmod(abs(total_minutes), 60)
    return f"UTC{sign}{hours:02d}:{minutes:02d}"


def format_shift(hours: float, lang: str = "en") -> str:
    """+1.0 -> '+1h'; -3.5 -> '-3h30m'; 0 -> 'same time' / 'jam sama'."""
    if hours == 0:
        return "jam sama" if lang == "id" else "same time"
    sign = "+" if hours > 0 else "-"
    total_minutes = round(abs(hours) * 60)
    whole, minutes = divmod(total_minutes, 60)
    if minutes == 0:
        return f"{sign}{whole}h"
    if whole == 0:
        return f"{sign}{minutes}m"
    return f"{sign}{whole}h{minutes:02d}m"


def day_shift_text(days: int, lang: str = "en") -> str:
    if days == 0:
        return "hari yang sama" if lang == "id" else "same day"
    if lang == "id":
        return f"{days:+d} hari"
    return f"{days:+d} day" if abs(days) == 1 else f"{days:+d} days"


def weekday_text(moment: datetime, lang: str = "en") -> str:
    return _WEEKDAYS.get(lang, _WEEKDAYS["en"])[moment.weekday()]


def resolve_zone(name: str) -> tuple[str, tzinfo]:
    """Resolve a zone name or alias to (canonical IANA name, tzinfo).

    Raises TzshiftError with a plain explanation for unknown names, and a
    specific hint when the system has no time zone database at all (common
    on Windows without the ``tzdata`` package).
    """
    cleaned = name.strip()
    canonical = ALIASES.get(cleaned.upper(), cleaned)
    if canonical == "UTC":
        return "UTC", timezone.utc
    try:
        return canonical, ZoneInfo(canonical)
    except (ZoneInfoNotFoundError, ValueError, KeyError):
        pass
    # Distinguish "no tz database on this machine" from "typo in the name".
    try:
        known = available_timezones()
    except (OSError, ValueError):  # pragma: no cover - no tz database
        known = set()
    if not known:
        raise TzshiftError(
            "no time zone database found on this system, so zone names like "
            f"{cleaned!r} cannot be resolved. Install it with: pip install tzdata "
            "(tzshift itself stays zero-dependency; tzdata is only the database)."
        ) from None
    hint = _suggest_zone(cleaned, known)
    message = f"unknown time zone {cleaned!r}."
    if hint:
        message += f" Did you mean {hint!r}?"
    message += " Run 'tzshift --list' to see valid names."
    raise TzshiftError(message) from None


def _suggest_zone(name: str, known: set[str]) -> str | None:
    lowered = name.lower()
    # Exact city match: "jakarta" -> "Asia/Jakarta".
    for zone in sorted(known):
        if zone.rsplit("/", 1)[-1].lower() == lowered:
            return zone
    for zone in sorted(known):
        if lowered in zone.lower():
            return zone
    return None


def list_zones(filter_text: str | None = None) -> list[str]:
    """All IANA zone names, optionally filtered by a case-insensitive substring."""
    try:
        zones = sorted(available_timezones())
    except (OSError, ValueError):  # pragma: no cover - no tz database
        zones = []
    if not zones:
        raise TzshiftError(
            "no time zone database found on this system. "
            "Install it with: pip install tzdata"
        )
    if filter_text:
        needle = filter_text.strip().lower()
        alias_hits = [
            f"{alias} ({target})"
            for alias, target in sorted(ALIASES.items())
            if needle in alias.lower() or needle in target.lower()
        ]
        return alias_hits + [z for z in zones if needle in z.lower()]
    return zones


def parse_moment(text: str, source_tz: tzinfo, *, today: datetime | None = None) -> datetime:
    """Parse user input into a naive datetime (wall clock in the source zone).

    Accepted: "2026-12-15 19:00", "2026-12-15T19:00:30", "2026-12-15"
    (midnight), "19:00" (today in the source zone). An explicit offset or
    trailing "Z" is kept: the result is then aware and defines the instant
    itself, whatever --from says.
    """
    cleaned = text.strip()
    match = _TIME_ONLY.match(cleaned)
    if match:
        base = today or datetime.now(source_tz)
        try:
            return datetime(
                base.year, base.month, base.day,
                int(match.group(1)), int(match.group(2)), int(match.group(3) or 0),
            )
        except ValueError as exc:
            raise TzshiftError(f"invalid time {text!r}: {exc}") from None
    iso = cleaned.replace(" ", "T", 1) if " " in cleaned else cleaned
    if iso.endswith(("Z", "z")):
        iso = iso[:-1] + "+00:00"
    if _DATE_ONLY.match(iso):
        iso += "T00:00"
    try:
        return datetime.fromisoformat(iso)
    except ValueError:
        raise TzshiftError(
            f"cannot parse date/time {text!r}. Use 'YYYY-MM-DD HH:MM', "
            "'YYYY-MM-DD', or 'HH:MM' for today."
        ) from None


def classify_wall_time(naive: datetime, tz: tzinfo) -> str:
    """'ok', 'nonexistent' (DST gap) or 'ambiguous' (DST fold) for a wall time.

    Round-trip test: attach the zone with each fold value, go to UTC and
    back; a wall time that survives is real. Neither surviving means the
    clock jumped over it; both surviving with different offsets means the
    clock repeated it.
    """
    survivors = []
    for fold in (0, 1):
        aware = naive.replace(tzinfo=tz, fold=fold)
        back = aware.astimezone(timezone.utc).astimezone(tz)
        if back.replace(tzinfo=None) == naive and back.utcoffset() == aware.utcoffset():
            survivors.append(aware)
    if not survivors:
        return "nonexistent"
    if len(survivors) == 2 and survivors[0].utcoffset() != survivors[1].utcoffset():
        return "ambiguous"
    return "ok"


def _conversion(zone: str, moment: datetime, source: datetime) -> Conversion:
    offset = moment.utcoffset() or timedelta(0)
    source_offset = source.utcoffset() or timedelta(0)
    return Conversion(
        zone=zone,
        label=_ZONE_LABELS.get(zone),
        moment=moment,
        offset_hours=offset.total_seconds() / 3600,
        shift_hours=(offset - source_offset).total_seconds() / 3600,
        day_shift=(moment.date() - source.date()).days,
    )


def convert(
    text: str | None = None,
    *,
    source: str = DEFAULT_SOURCE,
    targets: list[str] | tuple[str, ...] | None = None,
    fold: int = 0,
    now: datetime | None = None,
) -> Report:
    """Convert a date/time from one zone to one or more target zones.

    ``text=None`` means "right now". ``now`` (aware) can be injected for
    deterministic tests. Defaults suit Indonesia: source Asia/Jakarta
    (WIB), targets Jakarta/Makassar/Jayapura (WIB/WITA/WIT).
    """
    source_name, source_tz = resolve_zone(source)
    target_names = list(targets) if targets else list(DEFAULT_TARGETS)
    resolved_targets = [resolve_zone(name) for name in target_names]

    warnings: list[Warning_] = []
    status = "ok"

    if text is None:
        instant = now or datetime.now(timezone.utc)
        if instant.tzinfo is None:
            instant = instant.replace(tzinfo=timezone.utc)
        source_moment = instant.astimezone(source_tz)
    else:
        parsed = parse_moment(text, source_tz, today=now.astimezone(source_tz) if now else None)
        if parsed.tzinfo is not None:
            # Input carried its own offset/Z: it defines the instant.
            warnings.append(Warning_(
                code="offset-in-input",
                message_en=(
                    "the input already has a UTC offset, so --from was ignored; "
                    f"showing it in {source_name} as the source row"
                ),
                message_id=(
                    "input sudah punya offset UTC, jadi --from diabaikan; "
                    f"baris sumber ditampilkan dalam {source_name}"
                ),
            ))
            source_moment = parsed.astimezone(source_tz)
        else:
            status = classify_wall_time(parsed, source_tz)
            source_moment = parsed.replace(tzinfo=source_tz, fold=fold)
            if status == "nonexistent":
                warnings.append(Warning_(
                    code="nonexistent-time",
                    message_en=(
                        f"{parsed:%Y-%m-%d %H:%M} does not exist in {source_name}: "
                        "clocks jump forward over it (daylight saving). "
                        "Converted using the offset from before the jump -- "
                        "double-check the intended time."
                    ),
                    message_id=(
                        f"{parsed:%Y-%m-%d %H:%M} tidak ada di {source_name}: "
                        "jam melompat maju melewatinya (daylight saving). "
                        "Dikonversi memakai offset sebelum lompatan -- "
                        "periksa lagi jam yang dimaksud."
                    ),
                ))
            elif status == "ambiguous":
                other = parsed.replace(tzinfo=source_tz, fold=1 - fold)
                warnings.append(Warning_(
                    code="ambiguous-time",
                    message_en=(
                        f"{parsed:%Y-%m-%d %H:%M} happens twice in {source_name} "
                        "(clocks fall back). Using the "
                        f"{'first' if fold == 0 else 'second'} occurrence "
                        f"({format_offset(source_moment.utcoffset() or timedelta(0))}); "
                        f"the other is {format_offset(other.utcoffset() or timedelta(0))}. "
                        f"Use --fold {1 - fold} for the other one."
                    ),
                    message_id=(
                        f"{parsed:%Y-%m-%d %H:%M} terjadi dua kali di {source_name} "
                        "(jam mundur). Memakai kemunculan "
                        f"{'pertama' if fold == 0 else 'kedua'} "
                        f"({format_offset(source_moment.utcoffset() or timedelta(0))}); "
                        f"yang lain {format_offset(other.utcoffset() or timedelta(0))}. "
                        f"Pakai --fold {1 - fold} untuk yang lain."
                    ),
                ))

    source_conv = _conversion(source_name, source_moment, source_moment)
    target_convs = [
        _conversion(name, source_moment.astimezone(tz), source_moment)
        for name, tz in resolved_targets
    ]
    return Report(
        source=source_conv,
        targets=target_convs,
        warnings=warnings,
        source_status=status,
    )
