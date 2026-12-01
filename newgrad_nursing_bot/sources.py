"""Interfaces and demo data for job-board connectors."""

from collections.abc import Iterable
from typing import Protocol

from newgrad_nursing_bot.models import JobListing


class JobSource(Protocol):
    """Implement this interface for each approved job board or hospital site."""

    name: str

    def fetch_jobs(self) -> Iterable[JobListing]:
        """Fetch current listings and normalize them into JobListing objects."""
        ...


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
