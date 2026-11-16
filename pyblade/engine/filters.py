import calendar
import random as _random
import re
import textwrap
from datetime import date as date_type
from datetime import datetime, timedelta
from datetime import time as dtime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from html import escape as html_escape
from urllib.parse import quote

from .contexts import SafeContent, SafeString
from .registry import FilterRegistry

filters = FilterRegistry()


# STRING FILTERS
# --------------------------------------------
@filters.register()
def truncate(value, length):
    return str(value)[: int(length)]


@filters.register()
def excerpt(value, length, suffix: str = "..."):
    if len(str(value)) <= int(length):
        return str(value)
    return str(value)[: int(length)].rsplit(" ", 1)[0] + suffix


@filters.register()
def limit(value, length):
    return str(value)[: int(length)]


@filters.register()
def slugify(value):
    value = str(value).lower()
    value = re.sub(r"[^\w\s-]", "", value)
    value = re.sub(r"[-\s]+", "-", value)
    return value.strip("-")


@filters.register()
def capfirst(value):
    value = str(value)
    return value[:1].upper() + value[1:]


@filters.register()
def cut(value, arg):
    return str(value).replace(str(arg), "")


@filters.register(name="slice")
def slice_(value, arg):
    """Slice with Python's own notation, given as a string: "2", ":2", "1:3", "::2"."""
    try:
        bits = [int(bit) if bit else None for bit in str(arg).split(":")]
        return value[slice(*bits)]
    except (ValueError, TypeError):
        return value


@filters.register()
def wordcount(value):
    return len(str(value).split())


@filters.register()
def wordwrap(value, width):
    """Wrap lines at the given width, without ever cutting a word."""
    width = int(width)
    lines = str(value).split("\n")
    return "\n".join(
        textwrap.fill(line, width, break_long_words=False, break_on_hyphens=False) if line else "" for line in lines
    )


@filters.register()
def addslashes(value):
    return str(value).replace("\\", "\\\\").replace('"', '\\"').replace("'", "\\'")


@filters.register()
def urlencode(value, safe="/"):
    return quote(str(value), safe=safe)


@filters.register()
def striptags(value):
    value = str(value)
    # Until nothing changes: removing a tag may leave the pieces of another one joined
    while True:
        stripped = re.sub(r"<[^>]*?>", "", value)
        if stripped == value:
            return stripped
        value = stripped


@filters.register()
def make_list(value):
    return list(str(value))


@filters.register()
def stringformat(value, arg):
    """printf-style formatting, without the leading %: 5.stringformat("03d") is "005"."""
    try:
        return ("%" + str(arg)) % value
    except (ValueError, TypeError):
        return ""


@filters.register()
def truncatechars(value, length):
    """Cut to the given length, the ellipsis counting in it."""
    value, length = str(value), int(length)
    if len(value) <= length:
        return value
    return value[: max(length - 1, 0)] + "…"


@filters.register()
def truncatewords(value, count):
    value, count = str(value), int(count)
    words = value.split()
    if len(words) <= count:
        return value
    return " ".join(words[: max(count, 0)]) + " …"


# ESCAPING AND MARKUP
# --------------------------------------------
# {{ }} escapes what it displays and {!! !!} does not. These two change that for one
# value: they hand back a SafeString, which is displayed as it is in either of them.
def _escaped(value):
    if isinstance(value, SafeString):
        return value
    if value is None:
        return SafeString("")
    return SafeString(html_escape(str(value)))


@filters.register()
def safe(value):
    """Display the value as the markup it is, without escaping it."""
    if isinstance(value, SafeContent):
        return value
    return SafeString("" if value is None else str(value))


@filters.register()
def escape(value):
    """Display the value escaped, even within {!! !!}. What is escaped already is left as it is."""
    return _escaped(value)


@filters.register()
def force_escape(value):
    return _escaped(value)


@filters.register()
def escapeseq(value):
    return [_escaped(item) for item in value]


@filters.register()
def safeseq(value):
    return [safe(item) for item in value]


@filters.register()
def linebreaksbr(value):
    return SafeString(_escaped(value).replace("\r\n", "\n").replace("\n", "<br>"))


@filters.register()
def linebreaks(value):
    text = _escaped(value).replace("\r\n", "\n")
    paragraphs = re.split(r"\n{2,}", text)
    return SafeString("\n\n".join("<p>" + paragraph.replace("\n", "<br>") + "</p>" for paragraph in paragraphs))


_LINKABLE = re.compile(r'(https?://[^\s<>"]+|www\.[^\s<>"]+|[\w.+-]+@[\w-]+(?:\.[\w-]+)+)')
_TRAILING = ".,:;!?)'\""


def _urlize(value, limit=None):
    already = isinstance(value, SafeString)
    esc = (lambda text: text) if already else html_escape
    text = str(value)

    def shorten(shown):
        if limit is not None and len(shown) > limit:
            return shown[: max(limit - 1, 0)] + "…"
        return shown

    out = []
    last = 0
    for found in _LINKABLE.finditer(text):
        link = found.group(0)
        trimmed = link.rstrip(_TRAILING)
        out.append(esc(text[last : found.start()]))

        if "@" in trimmed and not trimmed.startswith(("http", "www")):
            out.append(f'<a href="mailto:{esc(trimmed)}">{esc(shorten(trimmed))}</a>')
        else:
            href = trimmed if trimmed.startswith("http") else "http://" + trimmed
            out.append(f'<a href="{esc(href)}" rel="nofollow">{esc(shorten(trimmed))}</a>')

        out.append(esc(link[len(trimmed) :]))
        last = found.end()

    out.append(esc(text[last:]))
    return SafeString("".join(out))


@filters.register()
def urlize(value):
    """Turn the web and mail addresses in a text into links. The rest is escaped."""
    return _urlize(value)


@filters.register()
def urlizetrunc(value, limit):
    return _urlize(value, int(limit))


# NUMERIC FILTERS
# --------------------------------------------
@filters.register()
def add(value, amount):
    return value + amount


@filters.register()
def subtract(value, amount):
    return value - amount


@filters.register()
def multiply(value, amount):
    return value * amount


@filters.register()
def divide(value, amount):
    return value / amount


@filters.register()
def currency(value, symbol="$", decimals=2):
    """Format as currency."""
    return f"{symbol} {value:,.{decimals}f}"


@filters.register()
def percentage(value, decimals=1):
    """Format as percentage."""
    return f"{value:.{decimals}f} %"


@filters.register()
def floatformat(value, places=-1):
    """Round to a number of decimal places, half up.

    Without one, or with a negative one, the decimals are dropped from a whole
    number and kept otherwise: 34.0 is "34", and 34.26 is "34.3" for -1, "34.260" for -3.
    """
    try:
        number = Decimal(str(value))
        places = int(places)
        if not number.is_finite():
            return ""

        quantum = Decimal(1).scaleb(-abs(places))
        rounded = number.quantize(quantum, rounding=ROUND_HALF_UP)
    except (InvalidOperation, ValueError, TypeError):
        return ""

    if rounded.is_zero():
        rounded = abs(rounded)
    if places < 0 and rounded == rounded.to_integral_value():
        rounded = rounded.quantize(Decimal(1))

    return f"{rounded:f}"


@filters.register()
def filesizeformat(value):
    try:
        size = float(value)
    except (ValueError, TypeError):
        size = 0.0

    sign = "-" if size < 0 else ""
    size = abs(size)

    if size < 1024:
        return f"{sign}{int(size)} byte" + ("" if int(size) == 1 else "s")

    for unit in ("KB", "MB", "GB", "TB", "PB"):
        size /= 1024
        if size < 1024 or unit == "PB":
            return f"{sign}{size:.1f} {unit}"


@filters.register()
def pluralize(value, suffixes="s"):
    """The ending for a count: "" for one, "s" for the others, or the "singular,plural" given."""
    suffixes = str(suffixes)
    if "," not in suffixes:
        suffixes = "," + suffixes

    bits = suffixes.split(",")
    if len(bits) != 2:
        return ""
    singular, plural = bits

    try:
        return singular if float(value) == 1 else plural
    except (ValueError, TypeError):
        pass
    try:
        return singular if len(value) == 1 else plural
    except TypeError:
        return ""


@filters.register()
def divisibleby(value, divisor):
    try:
        return int(value) % int(divisor) == 0
    except (ValueError, TypeError, ZeroDivisionError):
        return False


# COLLECTION FILTERS
# --------------------------------------------
@filters.register()
def length(value):
    return len(value)


@filters.register()
def random(value):
    try:
        return _random.choice(value)
    except (IndexError, TypeError):
        return ""


def _lookup(item, path):
    for part in path.split("."):
        if isinstance(item, dict):
            item = item[part]
        elif hasattr(item, part):
            item = getattr(item, part)
        else:
            item = item[int(part) if part.isdigit() else part]
    return item


def _sorted_by(value, key, reverse):
    try:
        return sorted(value, key=lambda item: _lookup(item, str(key)), reverse=reverse)
    except (KeyError, IndexError, TypeError, ValueError, AttributeError):
        return ""


@filters.register()
def dictsort(value, key):
    """Sort a list of dicts, or of objects, by a key. A dotted key reaches into them."""
    return _sorted_by(value, key, False)


@filters.register()
def dictsortreversed(value, key):
    return _sorted_by(value, key, True)


# DEFAULTS
# --------------------------------------------
@filters.register()
def default(value, fallback):
    return value or fallback


@filters.register()
def default_if_none(value, fallback):
    return fallback if value is None else value


@filters.register()
def yesno(value, words="yes,no,maybe"):
    bits = str(words).split(",")
    if len(bits) < 2:
        return value
    yes, no, maybe = (bits + [bits[1]])[:3] if len(bits) == 2 else bits[:3]

    if value is None:
        return maybe
    return yes if value else no


@filters.register()
def first(value):
    return value[0] if value else None


@filters.register()
def last(value):
    return value[-1] if value else None


@filters.register()
def join(value, sep=","):
    return sep.join(map(str, value))


# DATE AND TIME FILTERS
# --------------------------------------------
@filters.register()
def format(value, format="%Y-%m-%d"):
    """Format date with specified format string."""
    if not isinstance(value, datetime):
        return value
    return value.strftime(format)


@filters.register()
def humanize(value) -> str:
    """Human-readable relative time"""

    if not isinstance(value, datetime):
        return value

    now = datetime.now()

    diff = now - value

    if diff < timedelta(minutes=1):
        return "just now"
    elif diff < timedelta(hours=1):
        mins = int(diff.total_seconds() / 60)
        return f"{mins} minute{'s' if mins > 1 else ''} ago"
    elif diff < timedelta(days=1):
        hours = int(diff.total_seconds() / 3600)
        return f"{hours} hour{'s' if hours > 1 else ''} ago"
    elif diff < timedelta(days=7):
        days = int(diff.days)
        return f"{days} day{'s' if days > 1 else ''} ago"
    elif diff < timedelta(days=30):
        weeks = int(diff.days // 7)
        return f"{weeks} week{'s' if weeks > 1 else ''} ago"
    elif diff < timedelta(days=365):
        months = int(diff.days // 30)
        return f"{months} month{'s' if months > 1 else ''} ago"
    else:
        years = diff.days // 365
        return f"{years} year{'s' if years > 1 else ''} ago"


@filters.register()
def year(value):
    if isinstance(value, datetime):
        return value.year
    return value


_MONTHS = "January February March April May June July August September October November December".split()
_DAYS = "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split()
_AP_MONTHS = ["Jan.", "Feb.", "March", "April", "May", "June", "July", "Aug.", "Sept.", "Oct.", "Nov.", "Dec."]


def _as_datetime(value):
    if isinstance(value, datetime):
        return value
    if isinstance(value, date_type):
        return datetime(value.year, value.month, value.day)
    if isinstance(value, dtime):
        return datetime.combine(date_type(1970, 1, 1), value)
    return None


def _clock(moment):
    """The time as people say it: 1 a.m., 2:30 p.m., noon, midnight."""
    if moment.minute == 0 and moment.hour == 0:
        return "midnight"
    if moment.minute == 0 and moment.hour == 12:
        return "noon"
    hour = moment.hour % 12 or 12
    shown = str(hour) if moment.minute == 0 else f"{hour}:{moment.minute:02d}"
    return f"{shown} {'a.m.' if moment.hour < 12 else 'p.m.'}"


def _ordinal(day):
    if day in (11, 12, 13):
        return "th"
    return {1: "st", 2: "nd", 3: "rd"}.get(day % 10, "th")


_DATE_LETTERS = {
    "a": lambda m: "a.m." if m.hour < 12 else "p.m.",
    "A": lambda m: "AM" if m.hour < 12 else "PM",
    "b": lambda m: _MONTHS[m.month - 1][:3].lower(),
    "c": lambda m: m.isoformat(),
    "d": lambda m: f"{m.day:02d}",
    "D": lambda m: _DAYS[m.weekday()][:3],
    "f": lambda m: _clock(m).rsplit(" ", 1)[0] if m.hour % 12 or m.minute else "12",
    "F": lambda m: _MONTHS[m.month - 1],
    "g": lambda m: str(m.hour % 12 or 12),
    "G": lambda m: str(m.hour),
    "h": lambda m: f"{m.hour % 12 or 12:02d}",
    "H": lambda m: f"{m.hour:02d}",
    "i": lambda m: f"{m.minute:02d}",
    "j": lambda m: str(m.day),
    "l": lambda m: _DAYS[m.weekday()],
    "L": lambda m: str(calendar.isleap(m.year)),
    "m": lambda m: f"{m.month:02d}",
    "M": lambda m: _MONTHS[m.month - 1][:3],
    "n": lambda m: str(m.month),
    "N": lambda m: _AP_MONTHS[m.month - 1],
    "o": lambda m: str(m.isocalendar()[0]),
    "P": _clock,
    "s": lambda m: f"{m.second:02d}",
    "S": lambda m: _ordinal(m.day),
    "t": lambda m: str(calendar.monthrange(m.year, m.month)[1]),
    "u": lambda m: f"{m.microsecond:06d}",
    "U": lambda m: str(int(m.timestamp())),
    "w": lambda m: str((m.weekday() + 1) % 7),
    "W": lambda m: str(m.isocalendar()[1]),
    "y": lambda m: f"{m.year % 100:02d}",
    "Y": lambda m: str(m.year),
    "z": lambda m: str(m.timetuple().tm_yday),
}


def _strftime(moment, pattern):
    """Format with Django's letters, a backslash writing the next one as it is."""
    out = []
    chars = iter(pattern)
    for char in chars:
        if char == "\\":
            out.append(next(chars, ""))
        elif char in _DATE_LETTERS:
            out.append(_DATE_LETTERS[char](moment))
        else:
            out.append(char)
    return "".join(out)


@filters.register()
def date(value, pattern="N j, Y"):
    """Format a date or datetime with Django's format letters: "Y-m-d", "j F Y", "H:i"."""
    moment = _as_datetime(value)
    return "" if moment is None else _strftime(moment, str(pattern))


@filters.register()
def time(value, pattern="P"):
    moment = _as_datetime(value)
    return "" if moment is None else _strftime(moment, str(pattern))


# Largest first; each is how many seconds make one
_PERIODS = [
    ("year", 365 * 24 * 3600),
    ("month", 30 * 24 * 3600),
    ("week", 7 * 24 * 3600),
    ("day", 24 * 3600),
    ("hour", 3600),
    ("minute", 60),
]


def _interval(start, end):
    """How long from start to end, as its two largest units: "2 days, 3 hours"."""
    start, end = _as_datetime(start), _as_datetime(end)
    if start is None:
        return ""

    if end is None:
        end = datetime.now(start.tzinfo)

    try:
        seconds = int((end - start).total_seconds())
    except TypeError:
        # One has a timezone and the other has not
        return ""

    parts = []
    for index, (unit, length) in enumerate(_PERIODS):
        count, seconds = divmod(max(seconds, 0), length)
        if count:
            parts.append(f"{count} {unit}{'' if count == 1 else 's'}")
            # The next smaller unit only, and only if there is any of it
            following = seconds // _PERIODS[index + 1][1] if index + 1 < len(_PERIODS) else 0
            if following:
                unit, length = _PERIODS[index + 1]
                parts.append(f"{following} {unit}{'' if following == 1 else 's'}")
            break

    return ", ".join(parts) or "0 minutes"


@filters.register()
def timesince(value, now=None):
    """How long ago a date was: "2 days, 3 hours"."""
    if _as_datetime(value) is None:
        return ""
    return _interval(value, now)


@filters.register()
def timeuntil(value, now=None):
    moment = _as_datetime(value)
    if moment is None:
        return ""
    return _interval(now if now is not None else datetime.now(moment.tzinfo), value)
