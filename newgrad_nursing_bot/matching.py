"""the speicfic Rules for selecting job"""

import re
from dataclasses import dataclass

from newgrad_nursing_bot.models import JobListing


_INCLUDED_TITLE = re.compile(
    r"\bregistered nurse\b|\bRN\b|critical care sponsorship", re.IGNORECASE
)
_EXCLUDED_TITLE = re.compile(
    r"\bregistered practical nurse\b|\bRPN\b|\bnurse practitioner\b|"
    r"\bclinical nurse specialist\b|\bmanager\b|\beducator\b|\bresearch nurse\b",
    re.IGNORECASE,
)
_EXCLUDED_CARE_SETTING = re.compile(
    r"\blong[\s-]?term care\b|\bLTC\b|\bin[\s-]?home care\b|\bhome care\b",
    re.IGNORECASE,
)
_FULL_TIME = re.compile(r"\bfull[\s-]?time\b", re.IGNORECASE)
_ALLOWED_LOCATION = re.compile(r"\bToronto\b|\bNorth York\b|\bScarborough\b", re.IGNORECASE)
_ETOBICOKE = re.compile(r"\bEtobicoke\b", re.IGNORECASE)
_EXCLUDED_LOCATION = re.compile(
    r"\bBrampton\b|\bMississauga\b|\bThornhill\b|\bRichmond Hill\b|"
    r"\bVaughan\b|\bPickering\b|\bMarkham\b|\bAjax\b|\bOakville\b|"
    r"\bMilton\b|\bOshawa\b",
    re.IGNORECASE,
)
_BROAD_GTA = re.compile(r"\bGreater Toronto Area\b|\bGTA\b", re.IGNORECASE)
_LOCATION_METADATA = re.compile(r"\b(?:Ontario|ON|Canada)\b", re.IGNORECASE)

_POSITIVE_SIGNALS = (
    ("new grad", re.compile(r"\bnew[\s-]?grad\b", re.IGNORECASE)),
    ("NGG", re.compile(r"\bNGG\b", re.IGNORECASE)),
    (
        "Nursing Graduate Guarantee",
        re.compile(r"\bNursing Graduate Guarantee\b", re.IGNORECASE),
    ),
    ("BScN", re.compile(r"\bBScN\b", re.IGNORECASE)),
    ("BCLS", re.compile(r"\bBCLS\b", re.IGNORECASE)),
    ("sponsorship", re.compile(r"\bsponsorship\b", re.IGNORECASE)),
    ("talent pool", re.compile(r"\btalent pool\b", re.IGNORECASE)),
)

_REVIEW_TERMS = re.compile(
    r"\bACLS\b|\bPALS\b|\bspecialty certificate\w*\b|"
    r"\bcritical care certificate\w*\b|"
    r"\b(?:2\+|two or more|at least two|minimum(?: of)?\s+(?:2|two))"
    r"\s+years?(?:\s+of)?\s+experience\b",
    re.IGNORECASE,
)
_PREFERRED = re.compile(r"\bpreferred\b|\basset\b|\bwould be an advantage\b", re.IGNORECASE)


@dataclass(frozen=True)
class MatchDecision:
    """The result of applying the current job-search rules."""

    eligible: bool
    reasons: tuple[str, ...]
    positive_signals: tuple[str, ...]
    review_flags: tuple[str, ...]


def evaluate_listing(job: JobListing) -> MatchDecision:
    """Check hard filters and collect useful signals for a Discord alert.

    Qualification language is only flagged for manual review: reliably
    distinguishing required from preferred qualifications needs source-specific
    parsing and should not be guessed from a keyword alone.
    """
    hard_reasons = []
    title = job.title.strip()
    description = job.description.strip()
    location = job.location.strip()
    is_broad_gta = bool(_BROAD_GTA.search(location))
    location_details = _LOCATION_METADATA.sub("", _BROAD_GTA.sub("", location))
    # Collapse separators to a space rather than deleting them: 
    # was causing this: ("North York" -> "NorthYork"), which breaks the code
    location_details = re.sub(r"[\s,()|/:;-]+", " ", location_details).strip()

    if not _INCLUDED_TITLE.search(title):
        hard_reasons.append("title is not an RN/new-grad sponsorship role")
    if _EXCLUDED_TITLE.search(title):
        hard_reasons.append("title is an excluded nursing role")
    if _EXCLUDED_CARE_SETTING.search(f"{title} {description}"):
        hard_reasons.append("home-care or long-term-care role")
    # Some boards omit job type entirely (Workday) becomes a new flag rather than just nuking it
    employment_type = job.employment_type.strip()
    if employment_type and not _FULL_TIME.search(employment_type):
        hard_reasons.append("full-time status is not explicit")
    if _ETOBICOKE.search(location):
        hard_reasons.append("location is in Etobicoke")
    elif _EXCLUDED_LOCATION.search(location):
        hard_reasons.append("location is outside the preferred Toronto area")
    elif is_broad_gta and not location_details:
        pass
    elif not _ALLOWED_LOCATION.search(location_details):
        hard_reasons.append("location is outside the configured Toronto areas")

    combined_text = f"{title}\n{description}"
    positive_signals = tuple(
        label for label, pattern in _POSITIVE_SIGNALS if pattern.search(combined_text)
    )

    # flag as orange and have warning n shi (ui thing)
    review_flags = []
    if not employment_type:
        review_flags.append(
            "Job type is not stated on the posting; confirm it is full-time."
        )
    if is_broad_gta and not location_details:
        review_flags.append(
            "Location is only labeled GTA; confirm it is within the preferred area."
        )
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", description):
        if _REVIEW_TERMS.search(sentence) and not _PREFERRED.search(sentence):
            review_flags.append(f"Check qualification wording: {sentence.strip()}")

    return MatchDecision(
        eligible=not hard_reasons,
        reasons=tuple(hard_reasons),
        positive_signals=positive_signals,
        review_flags=tuple(review_flags),
    )
