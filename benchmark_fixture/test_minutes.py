import unittest

from benchmark_fixture.minutes import seconds_from_minutes


class MinuteConversionTests(unittest.TestCase):
    def test_one_minute_is_sixty_seconds(self):
        self.assertEqual(seconds_from_minutes(1), 60)
