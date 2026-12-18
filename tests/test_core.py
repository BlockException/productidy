import unittest
from datetime import datetime

from viertelzeit.core import (
    QuarterHourClock,
    format_announcement,
    format_clock,
    next_announcement,
)


class ClockTests(unittest.TestCase):
    def test_formats_24_hour_clock_and_spoken_message(self) -> None:
        moment = datetime(2026, 12, 18, 17, 15, 42)

        self.assertEqual(format_clock(moment), "17:15:42")
        self.assertEqual(format_announcement(moment), "Es ist 17:15.")

    def test_next_announcement_rolls_over_hour_and_day(self) -> None:
        self.assertEqual(
            next_announcement(datetime(2026, 12, 18, 17, 59, 58)),
            datetime(2026, 12, 18, 18, 0),
        )
        self.assertEqual(
            next_announcement(datetime(2026, 12, 18, 23, 59, 58)),
            datetime(2026, 12, 19, 0, 0),
        )

    def test_next_announcement_at_quarter_boundary_means_following_quarter(self) -> None:
        self.assertEqual(
            next_announcement(datetime(2026, 12, 18, 17, 15)),
            datetime(2026, 12, 18, 17, 30),
        )

    def test_scheduler_announces_only_when_entering_a_quarter_hour(self) -> None:
        clock = QuarterHourClock.starting_at(datetime(2026, 12, 18, 17, 14, 59))

        self.assertTrue(clock.update(datetime(2026, 12, 18, 17, 15, 0)))
        self.assertFalse(clock.update(datetime(2026, 12, 18, 17, 15, 1)))
        self.assertFalse(clock.update(datetime(2026, 12, 18, 17, 16, 0)))
        self.assertTrue(clock.update(datetime(2026, 12, 18, 17, 30, 5)))

    def test_scheduler_does_not_repeat_the_initial_quarter(self) -> None:
        clock = QuarterHourClock.starting_at(datetime(2026, 12, 18, 17, 15, 0))

        self.assertFalse(clock.update(datetime(2026, 12, 18, 17, 15, 1)))


if __name__ == "__main__":
    unittest.main()
