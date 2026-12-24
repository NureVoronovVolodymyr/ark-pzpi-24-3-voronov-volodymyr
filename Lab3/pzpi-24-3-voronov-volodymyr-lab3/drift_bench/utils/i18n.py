"""Утиліти інтернаціоналізації: одиниці вимірювання, часові пояси, формати дат і сортування."""

from datetime import datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from constants import Locale, UnitSystem

FEET_PER_METER = 3.280839895013123
INCHES_PER_METER = 39.37007874015748

UNIT_FACTORS: dict[UnitSystem, float] = {
    UnitSystem.SI: 1.0,
    UnitSystem.IMPERIAL: FEET_PER_METER,
    UnitSystem.US: INCHES_PER_METER,
}

UNIT_LABELS: dict[UnitSystem, str] = {
    UnitSystem.SI: "m",
    UnitSystem.IMPERIAL: "ft",
    UnitSystem.US: "in",
}

RTL_LOCALES = frozenset({"ar", "fa", "he", "ur"})

UKRAINIAN_ALPHABET = "абвгґдеєжзиіїйклмнопрстуфхцчшщьюя"
UKRAINIAN_ORDER = {char: index for index, char in enumerate(UKRAINIAN_ALPHABET)}


class InvalidTimezoneError(ValueError):
    """Виникає при передачі невідомого ідентифікатора часового поясу IANA."""


def convert_length(value_m: float, unit_system: UnitSystem) -> float:
    """Перетворює лінійну величину з метрів (SI) у задану систему мір."""
    return value_m * UNIT_FACTORS[unit_system]


def length_unit_label(unit_system: UnitSystem) -> str:
    """Повертає позначення одиниці довжини для вибраної системи мір."""
    return UNIT_LABELS[unit_system]


def get_text_direction(locale: str) -> str:
    """Повертає напрям письма (ltr або rtl) для коду мови."""
    base_locale = locale.split("-", maxsplit=1)[0].strip().lower()
    return "rtl" if base_locale in RTL_LOCALES else "ltr"


def format_timestamp(
    value: datetime,
    tz_name: str = "UTC",
    locale: str = Locale.UK.value,
) -> tuple[datetime, datetime, str]:
    """Повертає часову мітку в UTC, у локальному часовому поясі та у локалізованому форматі."""
    try:
        target_tz = ZoneInfo(tz_name)
    except (ZoneInfoNotFoundError, KeyError, ValueError) as exc:
        raise InvalidTimezoneError(f"Unsupported timezone: {tz_name}") from exc

    utc_dt = (
        value.replace(tzinfo=timezone.utc)
        if value.tzinfo is None
        else value.astimezone(timezone.utc)
    )
    local_dt = utc_dt.astimezone(target_tz)

    if locale == Locale.UK.value:
        formatted = local_dt.strftime("%d.%m.%Y %H:%M:%S %Z")
    else:
        formatted = local_dt.strftime("%Y-%m-%d %H:%M:%S %Z")

    return utc_dt, local_dt, formatted


def locale_sort_key(text: str, locale: str = Locale.UK.value) -> tuple[tuple[int, int], ...]:
    """Формує ключ сортування з урахуванням українського алфавіту (ґ, є, і, ї) та латиниці."""
    lowered = text.casefold()
    if locale == Locale.UK.value:
        key: list[tuple[int, int]] = []
        for char in lowered:
            if char in UKRAINIAN_ORDER:
                key.append((1, UKRAINIAN_ORDER[char]))
            elif char.isdigit():
                key.append((0, ord(char)))
            else:
                key.append((2, ord(char)))
        return tuple(key)
    return tuple((0, ord(char)) for char in lowered)
