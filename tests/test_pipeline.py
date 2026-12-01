import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from newgrad_nursing_bot.models import JobListing
from newgrad_nursing_bot.pipeline import run_once


class OneJobSource:
    name = "test"

    def __init__(self, job: JobListing) -> None:
        self.job = job

    def fetch_jobs(self) -> list[JobListing]:
        return [self.job]


class PipelineTests(unittest.TestCase):
    def test_posts_jobs_with_review_flags_and_passes_the_warning(self) -> None:
        job = JobListing(
            source="test",
            source_id="job-1",
            title="Registered Nurse",
            employer="Toronto Hospital",
            location="Toronto, Ontario",
            employment_type="Full-time",
            url="https://example.invalid/jobs/job-1",
            description="ACLS certification is required.",
        )
        webhook_url = "https://discord.example.invalid/webhook"

        with tempfile.TemporaryDirectory() as temporary_directory:
            state_path = Path(temporary_directory) / "seen_jobs.json"
            with patch("newgrad_nursing_bot.pipeline.post_job") as post_job:
                count = run_once(
                    [OneJobSource(job)],
                    state_path,
                    webhook_url,
                )

        self.assertEqual(count, 1)
        post_job.assert_called_once_with(
            webhook_url,
            job,
            (),
            ("Check qualification wording: ACLS certification is required.",),
        )


if __name__ == "__main__":
    unittest.main()
