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

    def test_allows_vague_gta_location_with_review_warning(self) -> None:
        decision = evaluate_listing(
            make_job(location="Greater Toronto Area, ON, Canada")
        )

        self.assertTrue(decision.eligible)
        self.assertTrue(
            any("Location is only labeled GTA" in flag for flag in decision.review_flags)
        )

    def test_rejects_out_of_area_places_even_if_gta_is_in_location(self) -> None:
        outside_locations = (
            "Brampton",
            "Mississauga",
            "Thornhill",
            "Richmond Hill",
            "Vaughan",
            "Pickering",
            "Markham",
            "Ajax",
            "Oakville",
            "Milton",
            "Oshawa",
        )

        for place in outside_locations:
            with self.subTest(place=place):
                decision = evaluate_listing(
                    make_job(location=f"Greater Toronto Area, {place}, ON")
                )

                self.assertFalse(decision.eligible)
                self.assertIn(
                    "location is outside the preferred Toronto area",
                    decision.reasons,
                )

    def test_accepts_allowed_areas_across_source_location_formats(self) -> None:
        allowed_locations = (
            "Toronto, Ontario",
            "North York, Ontario",
            "North York, ON",
            "North York",
            "Scarborough, Ontario",
            "Toronto (City), Ontario",
            "M5T 1P8, Toronto",
        )

        for place in allowed_locations:
            with self.subTest(place=place):
                decision = evaluate_listing(make_job(location=place))

                self.assertTrue(decision.eligible, decision.reasons)

    def test_unstated_job_type_is_flagged_not_rejected(self) -> None:
        decision = evaluate_listing(
            make_job(title="Registered Nurse (Talent Pool)", employment_type="")
        )

        self.assertTrue(decision.eligible, decision.reasons)
        self.assertTrue(
            any("Job type is not stated" in flag for flag in decision.review_flags)
        )

    def test_stated_non_full_time_job_type_is_still_rejected(self) -> None:
        decision = evaluate_listing(make_job(employment_type="Part time"))

        self.assertFalse(decision.eligible)
        self.assertIn("full-time status is not explicit", decision.reasons)

    def test_rejects_unrecognized_specific_place_with_gta_label(self) -> None:
        decision = evaluate_listing(
            make_job(location="Greater Toronto Area, Aurora, ON")
        )

        self.assertFalse(decision.eligible)
        self.assertIn(
            "location is outside the configured Toronto areas",
            decision.reasons,
        )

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
