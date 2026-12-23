import unittest

from benchmark_fixture.days import seconds_from_days


class DaysConversionTest(unittest.TestCase):
    def test_one_day_in_seconds(self):
        self.assertEqual(seconds_from_days(1), 86400)
