import unittest

from benchmark_fixture.hours import seconds_from_hours


class HoursTest(unittest.TestCase):
    def test_one_hour_in_seconds(self):
        self.assertEqual(seconds_from_hours(1), 3600)
