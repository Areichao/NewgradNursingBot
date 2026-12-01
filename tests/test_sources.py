import unittest
from datetime import date
from unittest.mock import patch

import pandas as pd

from newgrad_nursing_bot.sources import JobSpySource


class JobSpySourceTests(unittest.TestCase):
    def test_maps_salary_values_from_jobspy_results(self) -> None:
        rows = pd.DataFrame(
            [
                {
                    "id": "job-1",
                    "job_url": "https://example.invalid/jobs/job-1",
                    "title": "Registered Nurse",
                    "company": "Toronto Hospital",
                    "location": "Toronto, ON",
                    "job_type": "fulltime",
                    "description": "BScN\nApplication deadline: June 30, 2026",
                    "date_posted": "2026-01-01",
                    "min_amount": 30.0,
                    "max_amount": 45.0,
                    "currency": "CAD",
                    "interval": "hourly",
                }
            ]
        )
        rows.attrs["errors"] = {"glassdoor": "429 blocked"}

        with patch(
            "newgrad_nursing_bot.sources.scrape_jobs",
            return_value=rows,
        ) as scrape_jobs_mock:
            with self.assertLogs(
                "newgrad_nursing_bot.sources", level="WARNING"
            ) as captured_logs:
                jobs = list(JobSpySource().fetch_jobs())

        self.assertEqual(scrape_jobs_mock.call_count, 3)
        self.assertEqual(
            scrape_jobs_mock.call_args_list[0].kwargs["site_name"],
            ["indeed", "linkedin", "zip_recruiter", "glassdoor", "google"],
        )
        self.assertEqual(len(captured_logs.output), 1)
        self.assertIn("glassdoor", captured_logs.output[0])
        self.assertIn("429 blocked", captured_logs.output[0])
        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0].salary_min, 30.0)
        self.assertEqual(jobs[0].salary_max, 45.0)
        self.assertEqual(jobs[0].salary_currency, "CAD")
        self.assertEqual(jobs[0].salary_interval, "hourly")
        self.assertEqual(jobs[0].application_deadline, date(2026, 6, 30))


if __name__ == "__main__":
    unittest.main()
