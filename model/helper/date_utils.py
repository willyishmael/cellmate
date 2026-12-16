
from datetime import datetime, date
from openpyxl.utils.datetime import from_excel
import re


def format_date(value, period_start: str | None = None) -> str:
        """Ensure date formatted as yyyy-mm-dd string.

        Handles:
        - datetime objects
        - ISO-like 'YYYY-MM-DD' or 'YYYY/MM/DD' with optional time component
        - 'DD/MM/YYYY' and 'DD-MM-YYYY'
        - 'DD/MM' (no year) -> year taken from period_start ('YYYY-MM-DD'): a month
          before the start month belongs to the next year. Without period_start,
          assumes the current year.

        Falls back to returning the original string if parsing fails.
        """
        if isinstance(value, datetime):
            return value.strftime("%Y-%m-%d")

        s = str(value).strip()

        # Common full-date formats (including with time component)
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d", "%Y/%m/%d", "%d/%m/%Y", "%d-%m-%Y"):
            try:
                return datetime.strptime(s, fmt).strftime("%Y-%m-%d")
            except Exception:
                pass

        # Handle day-month with abbreviated or full month name, e.g. '26-Oct-2025' or '26-October-2025'
        for fmt in ("%d-%b-%Y", "%d-%B-%Y", "%d %b %Y", "%d %B %Y"):
            try:
                return datetime.strptime(s, fmt).strftime("%Y-%m-%d")
            except Exception:
                pass

        # Handle day/month without year, e.g. '08/10': take the year from the period
        try:
            if re.match(r"^\d{1,2}/\d{1,2}$", s):
                day_str, month_str = s.split("/")
                year = _year_in_period(int(month_str), period_start)
                dt = datetime(year=year, month=int(month_str), day=int(day_str))
                return dt.strftime("%Y-%m-%d")
        except Exception:
            pass

        # Fallback: return original string
        return s


def _year_in_period(month: int, period_start: str | None) -> int:
    """Year of a month inside a period starting at period_start ('YYYY-MM-DD').

    Periods run about a month (e.g. 26 Dec to 25 Jan), so a month before the
    start month belongs to the next year. Without a valid period_start, the
    current year is used.
    """
    try:
        start = datetime.strptime(str(period_start), "%Y-%m-%d")
    except (TypeError, ValueError):
        return datetime.now().year
    return start.year if month >= start.month else start.year + 1

def try_parse_date(value) -> date | None:
        """Try to parse a cell value into a datetime.date.

        Returns a datetime.date on success, or None when parsing fails.
        default_year: if provided, used when parsing day/month values without a year.
        """
        # Only accept native date/datetime, Excel serials, or strings in 'YYYY-MM-DD'.
        if value is None:
            return None

        if isinstance(value, datetime):
            return value.date()

        if isinstance(value, date):
            return value

        s = str(value).strip()
        if not s:
            return None

        try:
            # numeric cell value
            if isinstance(value, (int, float)):
                return from_excel(float(value)).date()
            # numeric string
            if s.replace('.', '', 1).isdigit():
                return from_excel(float(s)).date()
        except Exception:
            pass

        # Expect string in 'YYYY-MM-DD' exactly
        try:
            parsed = datetime.strptime(s, "%Y-%m-%d")
            return parsed.date()
        except Exception:
            return None