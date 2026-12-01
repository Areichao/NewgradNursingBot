import unittest
from datetime import date

from newgrad_nursing_bot.application_deadlines import parse_application_deadline


class ApplicationDeadlineTests(unittest.TestCase):
    def test_parses_deadline_with_clear_phrase_and_month_name(self) -> None:
        deadline = parse_application_deadline(
            "Apply by June 30th, 2026 to be considered."
        )

        self.assertEqual(deadline, date(2026, 6, 30))

    def test_parses_iso_date_after_closing_date_label(self) -> None:
        deadline = parse_application_deadline(
            "Closing date: 2026-06-30"
        )

        self.assertEqual(deadline, date(2026, 6, 30))

    def test_ignores_dates_without_deadline_context(self) -> None:
        deadline = parse_application_deadline(
            "Posted June 30, 2026. Interviews begin July 15, 2026."
        )

        self.assertIsNone(deadline)

    def test_ignores_ambiguous_numeric_deadline(self) -> None:
        deadline = parse_application_deadline("Apply by 06/07/2026")

        self.assertIsNone(deadline)


if __name__ == "__main__":
    unittest.main()
