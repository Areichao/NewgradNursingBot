import unittest

from newgrad_nursing_bot.matching import evaluate_listing
from newgrad_nursing_bot.models import JobListing


def make_job(**overrides: str) -> JobListing:
    values = {
        "source": "test",
        "source_id": "job-1",
        "title": "Registered Nurse - New Grad",
        "employer": "Toronto Hospital",
        "location": "Toronto, Ontario",
        "employment_type": "Full-time",
        "url": "https://example.invalid/jobs/job-1",
        "description": "BScN and BCLS. Specialty course completion preferred.",
    }
    values.update(overrides)
    return JobListing(**values)


class MatchingTests(unittest.TestCase):
    def test_accepts_full_time_new_grad_rn_and_collects_signals(self) -> None:
        decision = evaluate_listing(make_job())

        self.assertTrue(decision.eligible)
        self.assertIn("new grad", decision.positive_signals)
        self.assertIn("BScN", decision.positive_signals)
        self.assertFalse(decision.review_flags)

    def test_accepts_critical_care_sponsorship_title(self) -> None:
        decision = evaluate_listing(
            make_job(
                title="Critical Care Sponsorship",
                description="Full-time new graduate opportunity.",
            )
        )

        self.assertTrue(decision.eligible)
        self.assertIn("sponsorship", decision.positive_signals)

    def test_excludes_rpn_and_long_term_care(self) -> None:
        decision = evaluate_listing(
            make_job(
                title="Registered Practical Nurse",
                description="Long-term care role.",
            )
        )

        self.assertFalse(decision.eligible)
        self.assertIn("home-care or long-term-care role", decision.reasons)

    def test_requires_full_time_and_rejects_etobicoke(self) -> None:
        decision = evaluate_listing(
            make_job(employment_type="Part-time", location="Etobicoke, Ontario")
        )

        self.assertFalse(decision.eligible)
        self.assertIn("full-time status is not explicit", decision.reasons)
        self.assertIn("location is in Etobicoke", decision.reasons)

    def test_holds_unqualified_requirement_mentions_for_review(self) -> None:
        decision = evaluate_listing(
            make_job(description="ACLS certification is required.")
        )

        self.assertTrue(decision.eligible)
        self.assertTrue(decision.review_flags)

    def test_preferred_acls_does_not_require_manual_review(self) -> None:
        decision = evaluate_listing(make_job(description="ACLS preferred."))

        self.assertFalse(decision.review_flags)


if __name__ == "__main__":
    unittest.main()
