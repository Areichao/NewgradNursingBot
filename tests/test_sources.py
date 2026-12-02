import unittest
from datetime import date
from unittest.mock import Mock, patch

import pandas as pd

from newgrad_nursing_bot.sources import (
    JobSpySource,
    NursingCareersCanadaSource,
    RnCareersSource,
)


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


_MADGEX_RSS_SAMPLE = """<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0">
<channel>
<item>
<title>Blanche River Health : Registered Nurse</title>
<description>

Blanche River Health :
Emergency Department, full-time. Application deadline: June 30, 2026
Kirkland Lake, Ontario
</description>
<link>https://www.rncareers.ca/job/2181119/registered-nurse/?utm_source=rss</link>
<pubDate>Tue, 24 Nov 2026 19:24:00 -0500</pubDate>
<guid isPermaLink="true">https://www.rncareers.ca/job/2181119/registered-nurse/?utm_source=rss</guid>
</item>
<item>
<title>Holland Bloorview Kids Rehabilitation Hospital - 358010: Nursing Lead</title>
<description>
Salary Band - Band H ($53.06 - $66.31/hr):

Holland Bloorview Kids Rehabilitation Hospital - 358010:
Part-time coverage for a children's hospital.
North York, Ontario
</description>
<link>https://www.rncareers.ca/job/2181181/nursing-lead/?utm_source=rss</link>
<pubDate>Thu, 26 Nov 2026 15:49:00 -0500</pubDate>
<guid isPermaLink="true">https://www.rncareers.ca/job/2181181/nursing-lead/?utm_source=rss</guid>
</item>
<item>
<title>Missing link employer: Dropped listing</title>
<description>No link, should be skipped.</description>
<link></link>
<pubDate>Thu, 26 Nov 2026 15:49:00 -0500</pubDate>
</item>
</channel>
</rss>
"""


class MadgexRssSourceTests(unittest.TestCase):
    def test_parses_madgex_rss_feed_into_job_listings(self) -> None:
        response = Mock()
        response.content = _MADGEX_RSS_SAMPLE.encode("utf-8")
        response.raise_for_status = Mock()

        with patch(
            "newgrad_nursing_bot.sources.requests.get", return_value=response
        ) as get_mock:
            jobs = list(RnCareersSource().fetch_jobs())

        get_mock.assert_called_once_with(
            RnCareersSource.feed_url,
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=30,
        )
        self.assertEqual(len(jobs), 2)

        full_time_job = jobs[0]
        self.assertEqual(full_time_job.source, "rncareers")
        self.assertEqual(full_time_job.source_id, "2181119")
        self.assertEqual(full_time_job.title, "Registered Nurse")
        self.assertEqual(full_time_job.employer, "Blanche River Health")
        self.assertEqual(full_time_job.location, "Kirkland Lake, Ontario")
        self.assertEqual(full_time_job.employment_type, "Full-time")
        self.assertEqual(
            full_time_job.application_deadline, date(2026, 6, 30)
        )
        self.assertIsNone(full_time_job.salary_min)

        hourly_job = jobs[1]
        self.assertEqual(hourly_job.employer, "Holland Bloorview Kids Rehabilitation Hospital - 358010")
        self.assertEqual(hourly_job.title, "Nursing Lead")
        self.assertEqual(hourly_job.employment_type, "")
        self.assertEqual(hourly_job.salary_min, 53.06)
        self.assertEqual(hourly_job.salary_max, 66.31)
        self.assertEqual(hourly_job.salary_currency, "CAD")
        self.assertEqual(hourly_job.salary_interval, "hourly")

    def test_nursingcareerscanada_feed_url_is_scoped_to_ontario(self) -> None:
        self.assertIn("LocationId=4098798", NursingCareersCanadaSource.feed_url)
        self.assertIn("countrycode=CA", NursingCareersCanadaSource.feed_url)


if __name__ == "__main__":
    unittest.main()
