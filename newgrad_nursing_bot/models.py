"""Shared data types used by job sources and the matching pipeline."""

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class JobListing:
    """A normalized job posting, independent of its original job-board format."""

    source: str
    source_id: str
    title: str
    employer: str
    location: str
    employment_type: str
    url: str
    description: str
    posted_at: str = ""
    salary_min: float | None = None
    salary_max: float | None = None
    salary_currency: str = ""
    salary_interval: str = ""
    application_deadline: date | None = None

    @property
    def dedupe_key(self) -> str:
        """Return a stable source-qualified key for the seen-jobs store."""
        identity = self.source_id.strip() or self.url.strip().lower()
        return f"{self.source.strip().lower()}:{identity}"
