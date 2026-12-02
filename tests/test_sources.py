import unittest
from datetime import date
from unittest.mock import Mock, patch

import pandas as pd

from newgrad_nursing_bot.sources import (
    JobSpySource,
    NursingCareersCanadaSource,
    RnCareersSource,
    ScarboroughHealthNetworkSource,
    SickKidsSource,
    UhnSource,
    _employment_type_from_fte,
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


class WorkdaySourceTests(unittest.TestCase):
    def test_merges_search_results_with_posting_details(self) -> None:
        search_response = Mock(raise_for_status=Mock())
        search_response.json.return_value = {
            "jobPostings": [
                {"externalPath": "/job/General-Hospital/RN-Talent-Pool_JR1"},
                {"externalPath": "/job/General-Hospital/RN-PACU_JR2"},
                {"externalPath": "/job/General-Hospital/RN-Talent-Pool_JR1"},
            ]
        }

        details = {
            "/job/General-Hospital/RN-Talent-Pool_JR1": {
                "jobPostingInfo": {
                    "title": "Registered Nurse - Medicine (Talent Pool, 2026)",
                    "jobDescription": (
                        "Job Number: JR1&amp;#xa;"
                        "Minimum - Maximum Hourly Rate: $41.15 - $58.98&amp;#xa;"
                        "<p>BScN required.</p>"
                    ),
                    "location": "General Hospital",
                    "timeType": None,
                    "jobReqId": "JR1",
                    "startDate": "2026-12-01",
                    "externalUrl": "https://shn.invalid/job/RN-Talent-Pool_JR1",
                }
            },
            "/job/General-Hospital/RN-PACU_JR2": {
                "jobPostingInfo": {
                    "title": "Registered Nurse - PACU",
                    "jobDescription": "Job Type: Permanent, Part time",
                    "location": "General Hospital",
                    "timeType": "Part time",
                    "jobReqId": "JR2",
                    "startDate": "2026-11-20",
                    "externalUrl": "https://shn.invalid/job/RN-PACU_JR2",
                }
            },
        }

        def fake_get(url, **kwargs):
            path = url.replace(ScarboroughHealthNetworkSource.api_base, "")
            return Mock(raise_for_status=Mock(), json=Mock(return_value=details[path]))

        with patch(
            "newgrad_nursing_bot.sources.requests.post", return_value=search_response
        ) as post_mock:
            with patch("newgrad_nursing_bot.sources.requests.get", side_effect=fake_get):
                jobs = list(ScarboroughHealthNetworkSource().fetch_jobs())

        self.assertEqual(post_mock.call_count, 1)
        # The duplicated externalPath must only be fetched and emitted once.
        self.assertEqual(len(jobs), 2)

        talent_pool = jobs[0]
        self.assertEqual(talent_pool.source_id, "JR1")
        self.assertEqual(talent_pool.employer, "Scarborough Health Network")
        self.assertEqual(talent_pool.location, "General Hospital, Scarborough, Ontario")
        self.assertEqual(talent_pool.employment_type, "")
        self.assertEqual(talent_pool.salary_min, 41.15)
        self.assertEqual(talent_pool.salary_max, 58.98)
        self.assertEqual(talent_pool.salary_interval, "hourly")
        self.assertEqual(talent_pool.salary_currency, "CAD")
        self.assertIn("BScN required.", talent_pool.description)
        self.assertNotIn("<p>", talent_pool.description)

        self.assertEqual(jobs[1].employment_type, "Part time")


class SmartRecruitersSourceTests(unittest.TestCase):
    def test_prefers_status_line_over_collapsed_type_of_employment(self) -> None:
        list_response = Mock(raise_for_status=Mock())
        list_response.json.return_value = {"content": [{"id": "1"}, {"id": "2"}]}

        details = {
            "1": {
                "name": "Registered Nurse - POCU/PACU",
                "postingUrl": "https://jobs.smartrecruiters.com/UHN/1-rn-pocu",
                "company": {"name": "University Health Network"},
                "location": {"city": "Toronto", "region": "ON"},
                "releasedDate": "2026-12-01T00:00:00.000Z",
                # SmartRecruiters reports this as a bare "Contract"; the body
                # is the only place that says it is full-time.
                "typeOfEmployment": {"label": "Contract"},
                "compensation": {
                    "min": 41.15,
                    "max": 58.98,
                    "currency": "CAD",
                    "period": "HOURLY",
                },
                "jobAd": {
                    "sections": {
                        "companyDescription": {"text": "<p>UHN boilerplate.</p>"},
                        "jobDescription": {
                            "text": (
                                "<p>Status: Temporary Full Time (6 Months Contract)<br>"
                                "Closing Date: December 10, 2026</p>"
                            )
                        },
                        "qualifications": {"text": "<ul><li>BScN required</li></ul>"},
                    }
                },
            },
            "2": {
                "name": "Registered Nurse - Hemodialysis",
                "postingUrl": "https://jobs.smartrecruiters.com/UHN/2-rn-hemo",
                "company": {"name": "University Health Network"},
                "location": {"city": "Mississauga", "region": "ON"},
                "releasedDate": "2026-12-02T00:00:00.000Z",
                "typeOfEmployment": {"label": "Part-time"},
                "compensation": {},
                "jobAd": {"sections": {}},
            },
        }

        def fake_get(url, **kwargs):
            if url.endswith("/postings"):
                return list_response
            return Mock(
                raise_for_status=Mock(),
                json=Mock(return_value=details[url.rsplit("/", 1)[1]]),
            )

        with patch("newgrad_nursing_bot.sources.requests.get", side_effect=fake_get):
            jobs = list(UhnSource().fetch_jobs())

        self.assertEqual(len(jobs), 2)

        contract_job = jobs[0]
        self.assertEqual(
            contract_job.employment_type, "Temporary Full Time (6 Months Contract)"
        )
        self.assertEqual(contract_job.location, "Toronto, ON")
        self.assertEqual(contract_job.application_deadline, date(2026, 12, 10))
        self.assertEqual(contract_job.salary_interval, "hourly")
        self.assertIn("BScN required", contract_job.description)
        self.assertNotIn("boilerplate", contract_job.description)

        # No Status: line, so the API field is the fallback.
        self.assertEqual(jobs[1].employment_type, "Part-time")
        self.assertIsNone(jobs[1].salary_min)


def _ps_row(index: str, title: str, family: str, job_id: str) -> str:
    return (
        f"<li class='ps_grid-row' id='HRS_AGNT_RSLT_I$0_row_{index}'>"
        f"<span class='ps_box-value' id='SCH_JOB_TITLE${index}' >{title}</span>"
        f"<span class='ps_box-value' id='JOB_FAMILY_LABEL${index}' >{family}</span>"
        f"<span class='ps_box-value' "
        f"id='HRS_APP_JBSCH_I_HRS_JOB_OPENING_ID${index}' >{job_id}</span></li>"
    )


def _ps_field(field: str, label: str, value: str) -> str:
    return (
        f"<DIV id='win0div{field}'><DIV class='ps_box-label'>"
        f"<span class='ps-label'>{label}</span></DIV>"
        f"<span class='ps_box-value' id='{field}' >{value}</span></DIV>"
    )


class SickKidsSourceTests(unittest.TestCase):
    def test_fetches_details_only_for_nursing_rows(self) -> None:
        search_page = (
            _ps_row("1", "Paediatric Urologist", "Physicians", "22211")
            + _ps_row("2", "Registered Nurse - Operating Room", "Nursing", "19554")
        )
        detail_page = (
            _ps_field("HRS_SCH_WRK2_POSTING_TITLE", "Job Title",
                      "Registered Nurse - Operating Room")
            + _ps_field("HRS_SCH_WRK_HRS_DESCRLONG", "Location", "Toronto, Ontario")
            + _ps_field("HSC_TAM001_WRK_FTE", "FTE", "1.00")
            + _ps_field("HSC_TAM001_WRK_DESCR100",
                        "Min. to Max. Hourly Rate", "$41.15 - $58.98")
            + _ps_field("HSC_TAM001_WRK_HRS_JO_PST_OPN_DT", "Date Posted", "2024-06-05")
            + _ps_field("HSC_TAM001_WRK_HRS_JO_PST_CLS_DT",
                        "Deadline to Apply", "2026-12-09")
            + "<div id='win0divHRS_SCH_PSTDSC$0'><p>BScN required.</p></div>"
        )

        requested = []

        def fake_get(url, **kwargs):
            requested.append(url)
            body = detail_page if "JobOpeningId" in url else search_page
            return Mock(raise_for_status=Mock(), text=body)

        with patch("newgrad_nursing_bot.sources.requests.Session") as session_cls:
            session_cls.return_value = Mock(headers={}, get=Mock(side_effect=fake_get))
            jobs = list(SickKidsSource().fetch_jobs())

        # The urologist row must not trigger a detail request.
        self.assertEqual(len(requested), 2)
        self.assertNotIn("22211", "".join(requested))

        self.assertEqual(len(jobs), 1)
        job = jobs[0]
        self.assertEqual(job.source_id, "19554")
        self.assertEqual(job.title, "Registered Nurse - Operating Room")
        self.assertEqual(job.location, "Toronto, Ontario")
        # 1.0 FTE is the only full-time signal SickKids publishes.
        self.assertEqual(job.employment_type, "Full-time")
        self.assertEqual(job.salary_min, 41.15)
        self.assertEqual(job.salary_interval, "hourly")
        self.assertEqual(job.application_deadline, date(2026, 12, 9))
        self.assertIn("BScN required.", job.description)

    def test_blank_fte_is_left_unstated_rather_than_guessed(self) -> None:
        self.assertEqual(_employment_type_from_fte(""), "")
        self.assertEqual(_employment_type_from_fte("1.00"), "Full-time")
        self.assertEqual(_employment_type_from_fte("0.50"), "Part-time")


if __name__ == "__main__":
    unittest.main()
