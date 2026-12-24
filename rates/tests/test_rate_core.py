from django.test import SimpleTestCase

from rates.rate_core.core_utils import levelStepper, zoneStepper

# (zone, rate, title), expected rate
ZONE_CASES = [
    ((6, 21.10, "General"), 10.71),
    ((5, 21.10, "General"), 12.00),
    ((4, 21.10, "General"), 13.40),
    ((3, 21.10, "General"), 15.00),
    ((2, 21.10, "General"), 16.80),
    ((1, 21.10, "General"), 18.80),
    ((0, 21.10, "General"), 21.10),
]

# (level, zone, rate, title), expected rate
LEVEL_CASES = [
    ((1, 6, 10.71, "General"), 10.71),
    ((2, 6, 10.71, "General"), 11.80),
    ((3, 6, 10.71, "General"), 13.00),
    ((4, 6, 10.71, "General"), 14.30),
    ((5, 6, 10.71, "General"), 15.70),
    ((6, 6, 10.71, "General"), 18.80),
    ((7, 6, 10.71, "General"), 20.70),
    ((8, 6, 10.71, "General"), 22.80),
    ((9, 6, 10.71, "General"), 27.40),
    ((10, 6, 10.71, "General"), 30.10),
    ((11, 6, 10.71, "General"), 33.10),
    ((1, 5, 12.00, "General"), 12.00),
    ((2, 5, 12.00, "General"), 13.20),
    ((3, 5, 12.00, "General"), 14.50),
    ((4, 5, 12.00, "General"), 16.00),
    ((5, 5, 12.00, "General"), 17.60),
    ((6, 5, 12.00, "General"), 21.10),
    ((7, 5, 12.00, "General"), 23.20),
    ((8, 5, 12.00, "General"), 25.50),
    ((9, 5, 12.00, "General"), 30.60),
    ((10, 5, 12.00, "General"), 33.70),
    ((11, 5, 12.00, "General"), 37.10),
    ((1, 4, 13.40, "General"), 13.40),
    ((2, 4, 13.40, "General"), 14.70),
    ((3, 4, 13.40, "General"), 16.20),
    ((4, 4, 13.40, "General"), 17.80),
    ((5, 4, 13.40, "General"), 19.60),
    ((6, 4, 13.40, "General"), 23.50),
    ((7, 4, 13.40, "General"), 25.90),
    ((8, 4, 13.40, "General"), 28.50),
    ((9, 4, 13.40, "General"), 34.20),
    ((10, 4, 13.40, "General"), 37.60),
    ((11, 4, 13.40, "General"), 41.40),
    ((1, 3, 15.00, "General"), 15.00),
    ((2, 3, 15.00, "General"), 16.50),
    ((3, 3, 15.00, "General"), 18.20),
    ((4, 3, 15.00, "General"), 20.00),
    ((5, 3, 15.00, "General"), 22.00),
    ((6, 3, 15.00, "General"), 26.40),
    ((7, 3, 15.00, "General"), 29.00),
    ((8, 3, 15.00, "General"), 31.90),
    ((9, 3, 15.00, "General"), 38.30),
    ((10, 3, 15.00, "General"), 42.10),
    ((11, 3, 15.00, "General"), 46.30),
    ((1, 2, 16.80, "General"), 16.80),
    ((2, 2, 16.80, "General"), 18.50),
    ((3, 2, 16.80, "General"), 20.40),
    ((4, 2, 16.80, "General"), 22.40),
    ((5, 2, 16.80, "General"), 24.60),
    ((6, 2, 16.80, "General"), 29.50),
    ((7, 2, 16.80, "General"), 32.50),
    ((8, 2, 16.80, "General"), 35.80),
    ((9, 2, 16.80, "General"), 43.00),
    ((10, 2, 16.80, "General"), 47.30),
    ((11, 2, 16.80, "General"), 52.00),
    ((1, 1, 18.80, "General"), 18.80),
    ((2, 1, 18.80, "General"), 20.70),
    ((3, 1, 18.80, "General"), 22.80),
    ((4, 1, 18.80, "General"), 25.10),
    ((5, 1, 18.80, "General"), 27.60),
    ((6, 1, 18.80, "General"), 33.10),
    ((7, 1, 18.80, "General"), 36.40),
    ((8, 1, 18.80, "General"), 40.00),
    ((9, 1, 18.80, "General"), 48.00),
    ((10, 1, 18.80, "General"), 52.80),
    ((11, 1, 18.80, "General"), 58.10),
    ((1, 0, 21.10, "General"), 21.10),
    ((2, 0, 21.10, "General"), 23.20),
    ((3, 0, 21.10, "General"), 25.50),
    ((4, 0, 21.10, "General"), 28.10),
    ((5, 0, 21.10, "General"), 30.90),
    ((6, 0, 21.10, "General"), 37.10),
    ((7, 0, 21.10, "General"), 40.80),
    ((8, 0, 21.10, "General"), 44.90),
    ((9, 0, 21.10, "General"), 53.90),
    ((10, 0, 21.10, "General"), 59.30),
    ((11, 0, 21.10, "General"), 65.20),
]


class RateStepsTest(SimpleTestCase):
    def check(self, step, cases):
        for args, expected in cases:
            with self.subTest(args=args):
                self.assertEqual(step(*args), expected)

    def test_zone_rates(self):
        self.check(zoneStepper, ZONE_CASES)

    def test_level_rates(self):
        self.check(levelStepper, LEVEL_CASES)
