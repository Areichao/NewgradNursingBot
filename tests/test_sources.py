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

        with patch(
            "newgrad_nursing_bot.sources.scrape_jobs",
            return_value=rows,
        ):
            jobs = list(JobSpySource().fetch_jobs())

        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0].salary_min, 30.0)
        self.assertEqual(jobs[0].salary_max, 45.0)
        self.assertEqual(jobs[0].salary_currency, "CAD")
        self.assertEqual(jobs[0].salary_interval, "hourly")
        self.assertEqual(jobs[0].application_deadline, date(2026, 6, 30))


if __name__ == "__main__":
    unittest.main()
