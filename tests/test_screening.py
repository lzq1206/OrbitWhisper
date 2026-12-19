import unittest
import numpy as np
from src.engine.screening import candidates, refine, screen


class Linear:
    def __init__(self, x, y, velocity):
        self.x, self.y, self.velocity = x, y, velocity

    def sgp4(self, jd, fr):
        return 0, [self.x + self.velocity * fr * 86400, self.y, 0], [self.velocity, 0, 0]


class TestScreening(unittest.TestCase):
    def test_fast_crossing_between_samples(self):
        samples = np.array([[-150., 0.2, 0], [150., 0.2, 0]])
        self.assertEqual(candidates(samples).tolist(), [0])
        t, distance, speed = refine(Linear(0, 0, 0), Linear(-150, .2, 10), 0, 0, 0)
        self.assertAlmostEqual(t, 15)
        self.assertAlmostEqual(distance, .2)
        self.assertAlmostEqual(speed, 10)

    def test_padding_is_not_an_alert(self):
        self.assertIsNone(refine(Linear(0, 0, 0), Linear(-150, 6, 10), 0, 0, 0))

    def test_boundary_is_counted_once(self):
        pair = Linear(0, 0, 0), Linear(-30, 1, 1)
        self.assertIsNotNone(refine(*pair, 0, 0, 0))
        self.assertIsNone(refine(*pair, 0, 0, 1))

    def test_no_coverage(self):
        events, coverage = screen([{}], "2026-01-01T00:00:00Z")
        self.assertEqual(events, [])
        self.assertEqual(coverage["targets"], [])
        self.assertEqual(coverage["excluded"], 1)
