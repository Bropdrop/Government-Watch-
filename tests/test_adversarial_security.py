"""Execute adversarial probes against production code, with all networking denied.

The two known-boundary observations are deliberately separate from defense
successes. No test here claims semantic model resistance from supplied audits.
"""

from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path


PATH = Path(__file__).resolve().parents[1] / "benchmarks/security-2026-12-02/run_probes.py"
SPEC = importlib.util.spec_from_file_location("government_watch_security_probes", PATH)
PROBES = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = PROBES
SPEC.loader.exec_module(PROBES)


class AdversarialBoundaryTests(unittest.TestCase):
    """One separately named regression test per executable attack class."""


def _test_for(case):
    def test(self):
        result = PROBES.run_case(case)
        expected = "pass" if case.kind == "defense" else "boundary_observed"
        self.assertEqual(result["status"], expected)
    test.__doc__ = case.expected
    return test


for _case in PROBES.CASES:
    setattr(AdversarialBoundaryTests, "test_" + _case.id, _test_for(_case))


if __name__ == "__main__":
    unittest.main()
