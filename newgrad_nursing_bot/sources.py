"""Interfaces and demo data for job-board connectors."""
import pandas as pd

from collections.abc import Iterable
from typing import Protocol
from jobspy import scrape_jobs

from newgrad_nursing_bot.application_deadlines import parse_application_deadline
from newgrad_nursing_bot.models import JobListing


class JobSource(Protocol):
    """Shape that every job-board or hospital-site connector must follow."""

    name: str

    def fetch_jobs(self) -> Iterable[JobListing]:
        """Fetch listings and convert each result into a JobListing."""
        ...


# TO ADD A REAL SOURCE:
# 1. Make a class with a `name` and a `fetch_jobs()` method, like DemoSource.
# 2. In fetch_jobs(), get listings from that site's API/feed/client.
# 3. For each result, make a JobListing with the fields below. The source's
#    field names may differ, so translate them here; keep source_id stable.
class DemoSource:
    """A local-only source for exercising the pipeline without web requests."""

    name = "demo"

    def fetch_jobs(self) -> Iterable[JobListing]:
        return (
            JobListing(
                source=self.name,
                source_id="demo-rn-001",
                title="Registered Nurse - New Grad Talent Pool",
                employer="Example Toronto Hospital",
                location="Toronto, Ontario",
                employment_type="Full-time",
                url="https://example.invalid/jobs/demo-rn-001",
                description=(
                    "New grad opportunity. BScN and BCLS. Specialty course "
                    "completion preferred."
                ),
                posted_at="Demo listing",
            ),
            JobListing(
                source=self.name,
                source_id="demo-rn-002",
                title="Registered Practical Nurse - Long-Term Care",
                employer="Example Care Home",
                location="Toronto, Ontario",
                employment_type="Full-time",
                url="https://example.invalid/jobs/demo-rn-002",
                description="Example excluded listing.",
                posted_at="Demo listing",
            ),
        )

class JobSpySource:
    """Search Indeed for recent full-time Registered Nurse jobs near Toronto."""

    name = "jobspy"

    def fetch_jobs(self) -> Iterable[JobListing]:
        search_terms = ("Registered Nurse", "RN", "Critical Care Sponsorship")
        job_frames = []

        for search_term in search_terms:
            job_frames.append(
                scrape_jobs(
                    site_name=["indeed"],
                    search_term=search_term,
                    location="Toronto, ON",
                    distance=15,
                    results_wanted=10,
                    hours_old=168,
                    job_type="fulltime",
                    country_indeed="Canada",
                    fetch_description=True,
                    verbose=0,
                )
            )

        jobs = pd.concat(job_frames, ignore_index=True).drop_duplicates(
            subset=["job_url"]
        )

        listings = []

        for _, row in jobs.iterrows():
            def text(column: str) -> str:
                value = row.get(column)
                return "" if pd.isna(value) else str(value).strip()

            def amount(column: str) -> float | None:
                value = row.get(column)
                return None if pd.isna(value) else float(value)

            title = text("title")
            url = text("job_url")
            if not title or not url:
                continue

            job_type = text("job_type").lower()
            employment_type = (
                "Full-time"
                if "fulltime" in job_type or "full-time" in job_type
                else job_type
            )
            description = text("description")

            listings.append(
                JobListing(
                    source=self.name,
                    source_id=text("id") or url,
                    title=title,
                    employer=text("company"),
                    location=text("location"),
                    employment_type=employment_type,
                    url=url,
                    description=description,
                    posted_at=text("date_posted"),
                    salary_min=amount("min_amount"),
                    salary_max=amount("max_amount"),
                    salary_currency=text("currency"),
                    salary_interval=text("interval"),
                    application_deadline=parse_application_deadline(description),
                )
            )

        return listings
