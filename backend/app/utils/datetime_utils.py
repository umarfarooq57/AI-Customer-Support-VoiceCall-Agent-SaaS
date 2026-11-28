"""
Inbound Voice Agent — Date/Time Parsing & Validation Utilities
AUTOMATE · QUALIFY · BOOK · GROW

Proper natural-language date/time parsing that replaces the broken
`datetime.now() + timedelta(days=1)` approach.

Supports:
  - ISO format: "2024-01-15", "10:00 AM"
  - Natural language: "next Monday", "tomorrow at 2 PM"
  - Relative: "in 3 days", "next week"
  - Mixed: "Jan 15 at 10 AM", "Friday morning"
"""
import re
import datetime
import structlog
from dateutil import parser as dateutil_parser
from dateutil.relativedelta import relativedelta, MO, TU, WE, TH, FR, SA, SU
import pytz

logger = structlog.get_logger()

# Day name to dateutil constant mapping
_DAY_MAP = {
    "monday": MO, "mon": MO,
    "tuesday": TU, "tue": TU, "tues": TU,
    "wednesday": WE, "wed": WE,
    "thursday": TH, "thu": TH, "thur": TH, "thurs": TH,
    "friday": FR, "fri": FR,
    "saturday": SA, "sat": SA,
    "sunday": SU, "sun": SU,
}

# Time-of-day defaults when user says "morning", "afternoon", etc.
_TIME_OF_DAY = {
    "morning": datetime.time(9, 0),
    "subah": datetime.time(9, 0),       # Urdu: morning
    "afternoon": datetime.time(14, 0),
    "dopahar": datetime.time(14, 0),     # Urdu: afternoon
    "evening": datetime.time(17, 0),
    "sham": datetime.time(17, 0),        # Urdu: evening
}


def parse_date(date_str: str, timezone: str = "UTC") -> datetime.date | None:
    """
    Parse a date string (ISO or natural language) into a date object.
    Returns None if parsing fails.

    Examples:
      "2024-01-15"      → date(2024, 1, 15)
      "next Monday"     → the upcoming Monday
      "tomorrow"        → today + 1
      "kal"             → today + 1 (Urdu)
      "Jan 15"          → Jan 15 of current/next year
    """
    if not date_str:
        return None

    date_str = date_str.strip().lower()
    tz = pytz.timezone(timezone)
    today = datetime.datetime.now(tz).date()

    # Handle common natural language (English + Urdu/Hinglish)
    if date_str in ("today", "aaj"):
        return today
    if date_str in ("tomorrow", "kal", "kal ko"):
        return today + datetime.timedelta(days=1)
    if date_str in ("day after tomorrow", "parso", "parson"):
        return today + datetime.timedelta(days=2)

    # Handle "next <day>" or just a day name
    next_match = re.match(r"(?:next\s+|agle\s+)?(\w+)", date_str)
    if next_match:
        day_word = next_match.group(1).lower()
        if day_word in _DAY_MAP:
            day_const = _DAY_MAP[day_word]
            # Find the next occurrence of that weekday
            next_day = today + relativedelta(weekday=day_const(+1))
            # If it's today and user said "next", push to next week
            if next_day == today and "next" in date_str:
                next_day = today + relativedelta(weekday=day_const(+2))
            return next_day

    # Handle "in X days"
    in_days_match = re.match(r"in\s+(\d+)\s+days?", date_str)
    if in_days_match:
        days = int(in_days_match.group(1))
        return today + datetime.timedelta(days=days)

    # Handle "next week"
    if date_str in ("next week", "agle hafte"):
        return today + datetime.timedelta(weeks=1)

    # Try dateutil parser for ISO and other standard formats
    try:
        parsed = dateutil_parser.parse(date_str, fuzzy=True, dayfirst=False)
        result_date = parsed.date()
        # If the parsed date is in the past, assume next year
        if result_date < today:
            result_date = result_date.replace(year=result_date.year + 1)
        return result_date
    except (ValueError, OverflowError):
        pass

    logger.warning("date_parse_failed", input=date_str)
    return None


def parse_time(time_str: str) -> datetime.time | None:
    """
    Parse a time string into a time object.
    Returns None if parsing fails.

    Examples:
      "10:00 AM"    → time(10, 0)
      "2 PM"        → time(14, 0)
      "14:30"       → time(14, 30)
      "morning"     → time(9, 0)
      "10 baje"     → time(10, 0) (Urdu: "10 o'clock")
    """
    if not time_str:
        return None

    time_str = time_str.strip().lower()

    # Handle named times of day
    for keyword, default_time in _TIME_OF_DAY.items():
        if keyword in time_str:
            return default_time

    # Handle Urdu "X baje" (X o'clock)
    baje_match = re.match(r"(\d{1,2})\s*baje", time_str)
    if baje_match:
        hour = int(baje_match.group(1))
        # Assume PM if hour is 1-6 (common in conversation)
        if 1 <= hour <= 6:
            hour += 12
        return datetime.time(min(hour, 23), 0)

    # Try dateutil parser
    try:
        parsed = dateutil_parser.parse(time_str, fuzzy=True)
        return parsed.time()
    except (ValueError, OverflowError):
        pass

    # Try simple patterns like "2pm", "10am"
    simple_match = re.match(r"(\d{1,2})(?::(\d{2}))?\s*(am|pm)?", time_str)
    if simple_match:
        hour = int(simple_match.group(1))
        minute = int(simple_match.group(2) or 0)
        meridiem = simple_match.group(3)
        if meridiem == "pm" and hour < 12:
            hour += 12
        elif meridiem == "am" and hour == 12:
            hour = 0
        if 0 <= hour <= 23 and 0 <= minute <= 59:
            return datetime.time(hour, minute)

    logger.warning("time_parse_failed", input=time_str)
    return None


def parse_appointment_datetime(
    date_str: str | None,
    time_str: str | None,
    timezone: str = "UTC",
    duration_minutes: int = 30,
) -> tuple[datetime.datetime, datetime.datetime]:
    """
    Parse date and time strings into timezone-aware start and end datetimes.

    Falls back to sensible defaults:
      - If date is unparseable: next business day
      - If time is unparseable: 10:00 AM

    Returns:
      (start_datetime, end_datetime) — both timezone-aware
    """
    tz = pytz.timezone(timezone)
    now = datetime.datetime.now(tz)

    # Parse date
    parsed_date = parse_date(date_str, timezone) if date_str else None
    if parsed_date is None:
        # Default: next business day
        parsed_date = now.date() + datetime.timedelta(days=1)
        # Skip to Monday if falls on weekend
        while parsed_date.weekday() >= 5:
            parsed_date += datetime.timedelta(days=1)
        logger.info("date_defaulted_to_next_business_day", fallback=str(parsed_date))

    # Parse time
    parsed_time = parse_time(time_str) if time_str else None
    if parsed_time is None:
        parsed_time = datetime.time(10, 0)  # Default: 10 AM
        logger.info("time_defaulted_to_10am")

    # Combine and localize
    start_dt = datetime.datetime.combine(parsed_date, parsed_time)
    if start_dt.tzinfo is None:
        start_dt = tz.localize(start_dt)

    end_dt = start_dt + datetime.timedelta(minutes=duration_minutes)

    return start_dt, end_dt


def validate_email(email: str | None) -> str | None:
    """Basic email validation. Returns cleaned email or None."""
    if not email:
        return None
    email = email.strip().lower()
    if re.match(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$", email):
        return email
    logger.warning("invalid_email_rejected", email=email)
    return None


def validate_phone(phone: str | None) -> str | None:
    """Basic phone validation. Returns cleaned phone or None."""
    if not phone:
        return None
    # Strip all non-digit chars except +
    cleaned = re.sub(r"[^\d+]", "", phone.strip())
    if len(cleaned) >= 7:  # Minimum reasonable phone length
        return cleaned
    logger.warning("invalid_phone_rejected", phone=phone)
    return None


def is_within_working_hours(
    dt: datetime.datetime,
    working_hours: dict | None,
    timezone: str = "UTC",
) -> bool:
    """
    Check if a datetime falls within the organization's working hours.

    working_hours format: {"mon": {"start": "09:00", "end": "17:00"}, ...}
    Returns True if working_hours is None (no restrictions).
    """
    if not working_hours:
        return True  # No working hours configured = always open

    tz = pytz.timezone(timezone)
    local_dt = dt.astimezone(tz)
    day_name = local_dt.strftime("%a").lower()  # "mon", "tue", etc.

    day_config = working_hours.get(day_name)
    if not day_config:
        return False  # Day not in working hours = closed

    try:
        start_str = day_config.get("start", "09:00")
        end_str = day_config.get("end", "17:00")
        start_time = datetime.datetime.strptime(start_str, "%H:%M").time()
        end_time = datetime.datetime.strptime(end_str, "%H:%M").time()
        return start_time <= local_dt.time() <= end_time
    except (ValueError, AttributeError):
        return True  # If parsing fails, don't block
