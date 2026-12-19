import math
import unittest

import numpy as np
from scipy.stats import ncx2

from src.engine.encounter import plane_pc


class TestEncounter(unittest.TestCase):
    def test_isotropic(self):
        for offset in (0, 15, 70):
            pc = plane_pc([offset, 0], 100*np.eye(2), 5)
            self.assertAlmostEqual(pc, ncx2.cdf(.25, 2, (offset/10)**2), places=12)

    def test_rotation(self):
        rotation = np.array([[.8, -.6], [.6, .8]])
        cov = np.diag([30, 400])
        mean = np.array([10, 20])
        self.assertAlmostEqual(plane_pc(mean, cov, 4),
                               plane_pc(rotation @ mean, rotation @ cov @ rotation.T, 4), places=12)

    def test_invalid_inputs(self):
        for cov in ([[1, 0], [0, 0]], [[1, 1], [0, 1]], [[math.nan, 0], [0, 1]]):
            with self.assertRaises(ValueError):
                plane_pc([0, 0], cov, 1)
        self.assertIsNone(plane_pc([500, 0], np.eye(2), 1))
