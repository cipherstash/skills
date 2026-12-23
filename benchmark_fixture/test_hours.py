import unittest

from benchmark_fixture.hours import seconds_from_hours


class HoursConversionTest(unittest.TestCase):
    def test_two_hours_in_seconds(self):
        self.assertEqual(seconds_from_hours(2), 7200)
