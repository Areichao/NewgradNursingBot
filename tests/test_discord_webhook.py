import io
import json
import unittest
from datetime import date
from unittest.mock import patch
from urllib.error import HTTPError

from newgrad_nursing_bot.discord_webhook import post_job
from newgrad_nursing_bot.models import JobListing


class DiscordWebhookTests(unittest.TestCase):
    def test_includes_salary_range_and_pay_period_in_embed(self) -> None:
        job = JobListing(
            source="test",
            source_id="job-1",
            title="Registered Nurse",
            employer="Toronto Hospital",
            location="Toronto, Ontario",
            employment_type="Full-time",
            url="https://example.invalid/jobs/job-1",
            description="",
            salary_min=30.0,
            salary_max=45.0,
            salary_currency="CAD",
            salary_interval="hourly",
            application_deadline=date(2026, 6, 30),
        )

        with patch("newgrad_nursing_bot.discord_webhook.urlopen") as mocked_urlopen:
            post_job("https://discord.example.invalid/webhook", job, ())

        request = mocked_urlopen.call_args.args[0]
        payload = json.loads(request.data.decode("utf-8"))
        salary_field = next(
            field for field in payload["embeds"][0]["fields"]
            if field["name"] == "Salary"
        )
        deadline_field = next(
            field for field in payload["embeds"][0]["fields"]
            if field["name"] == "Apply by"
        )

        self.assertEqual(salary_field["value"], "CAD 30-45 per hour")
        self.assertEqual(deadline_field["value"], "Jun 30, 2026")

    def test_http_error_shows_response_details_without_exposing_webhook_url(self) -> None:
        job = JobListing(
            source="test",
            source_id="job-1",
            title="Registered Nurse",
            employer="Toronto Hospital",
            location="Toronto, Ontario",
            employment_type="Full-time",
            url="https://example.invalid/jobs/job-1",
            description="",
        )
        webhook_url = "https://discord.example.invalid/secret-token"
        error = HTTPError(
            webhook_url,
            403,
            "Forbidden",
            {},
            io.BytesIO(b'{"message":"Missing Access","code":50001}'),
        )

        with patch(
            "newgrad_nursing_bot.discord_webhook.urlopen",
            side_effect=error,
        ) as mocked_urlopen:
            with self.assertRaises(RuntimeError) as raised:
                post_job(webhook_url, job, ())

        self.assertIn("Missing Access", str(raised.exception))
        self.assertNotIn("secret-token", str(raised.exception))
        request = mocked_urlopen.call_args.args[0]
        self.assertEqual(
            request.get_header("User-agent"),
            "DiscordBot (https://github.com/Areichao/NewgradNursingBot, 0.1)",
        )


if __name__ == "__main__":
    unittest.main()
