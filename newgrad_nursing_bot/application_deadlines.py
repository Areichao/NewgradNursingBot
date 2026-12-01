"""Parse clearly labeled application deadlines from job descriptions."""

import re
from datetime import date, datetime


_MONTH = (
    r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|"
    r"Jul(?:y)?|Aug(?:ust)?|Sep(?:tember|t)?|Oct(?:ober)?|Nov(?:ember)?|"
    r"Dec(?:ember)?)"
)
_DEADLINE_CUE = re.compile(
    r"\b(?:"
    r"apply\s+(?:by|before)|"
    r"application\s+(?:deadline|closing date)|"
    r"applications?\s+(?:(?:will|are)\s+)?(?:close|closing|due)|"
    r"applications?\s+accepted\s+until|"
    r"closing\s+date|"
    r"posting\s+(?:closes|close date)|"
    r"deadline\s+to\s+apply"
    r")\b\s*[:\-]?\s*(?:on\s+)?",
    re.IGNORECASE,
)
_DATE_TOKEN = re.compile(
    rf"\b(?:"
    rf"\d{{4}}-\d{{1,2}}-\d{{1,2}}|"
    rf"{_MONTH}\s+\d{{1,2}}(?:st|nd|rd|th)?[,]?\s+\d{{4}}|"
    rf"\d{{1,2}}(?:st|nd|rd|th)?\s+{_MONTH}[,]?\s+\d{{4}}"
    rf")\b",
    re.IGNORECASE,
)
_DATE_FORMATS = (
    "%Y-%m-%d",
    "%B %d, %Y",
    "%B %d %Y",
    "%b %d, %Y",
    "%b %d %Y",
    "%d %B %Y",
    "%d %b %Y",
)


def parse_application_deadline(description: str) -> date | None:
    """Return a deadline only when a clear cue and unambiguous full date exist."""
    for line in description.splitlines():
        for cue in _DEADLINE_CUE.finditer(line):
            sentence = re.split(r"[.;]", line[cue.end() :], maxsplit=1)[0]
            date_match = _DATE_TOKEN.search(sentence)
            if not date_match:
                continue

            date_text = re.sub(
                r"(\d)(st|nd|rd|th)\b",
                r"\1",
                date_match.group(),
                flags=re.IGNORECASE,
            )
            for date_format in _DATE_FORMATS:
                try:
                    return datetime.strptime(date_text, date_format).date()
                except ValueError:
                    continue
    return None
