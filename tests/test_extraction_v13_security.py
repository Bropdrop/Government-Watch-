"""Independent bounded controls for profile1.3 annotations and failed-run records."""
import importlib.util
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'benchmarks/extraction-1.3-2026-12-02/security_review/reproduce_v13_security.py'
SPEC = importlib.util.spec_from_file_location('extraction_v13_security_controls', SCRIPT)
controls = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(controls)


class IndependentProfile13SecurityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.current = controls.load_runner(ROOT / 'scripts/benchmark_extraction_v13.py', 'security_current_runner')

    def check_rejected(self, mode, reason):
        outcome = controls.harness_probe(self.current, mode)
        self.assertEqual(outcome['status'], 'rejected')
        self.assertIn(reason, outcome['reason'])

    def test_parser_annotation_context_and_default_resource_boundaries(self):
        # Assertions in each independently authored control check exact wording,
        # nesting, offsets, context distinctions or whole-document rejection.
        self.assertEqual(len(controls.parser_controls()), 38)

    def test_failed_attempt_execution_cannot_predate_freeze(self):
        self.check_rejected('failed_before_freeze', 'predates the committed freeze')

    def test_missing_attempt_execution_cannot_predate_freeze(self):
        self.check_rejected('missing_before_freeze', 'predates the committed freeze')

    def test_failed_attempt_execution_cannot_predate_its_finish(self):
        self.check_rejected('failed_before_attempt_finished', 'predates a completed source attempt')

    def test_successful_sources_cannot_declare_zero_requests(self):
        self.check_rejected('downloaded_zero_requests', 'request count')

    def test_failed_requests_cannot_declare_zero_attempts(self):
        self.check_rejected('failed_zero_requests', 'request count')

    def test_failed_attempt_needs_chronology_metadata(self):
        self.check_rejected('failed_missing_attempt_metadata', 'timestamp is required')

    def test_failed_attempt_cannot_end_before_start(self):
        self.check_rejected('failed_reversed_attempt_interval', 'reversed times')

    def test_retained_document_must_fall_inside_attempt_interval(self):
        self.check_rejected('downloaded_outside_attempt_interval', 'outside its recorded request attempt')

    def test_old_and_new_request_attempts_remain_sequential(self):
        self.check_rejected('failed_overlapping_side_attempts', 'sequential timing')

    def test_positive_complete_failed_and_missing_cases_remain_visible(self):
        for mode in ('failed_after_attempt', 'downloaded_two_requests', 'missing_after_freeze'):
            with self.subTest(mode=mode):
                outcome = controls.harness_probe(self.current, mode)
                self.assertEqual(outcome['status'], 'accepted')
                if mode != 'downloaded_two_requests':
                    self.assertEqual(outcome['profile_statuses'], {'1.2': 'unavailable', '1.3': 'unavailable'})

    def test_archived_loopholes_and_repairs_reproduce(self):
        self.assertEqual(len(controls.harness_controls()), 12)

    def test_matching_imported_package_location_binds_parser_bytes(self):
        observations = controls.import_origin_controls()
        self.assertEqual(observations[0]['observed'], 'accepted')

    def test_mismatched_reported_module_origin_rejects(self):
        observations = controls.import_origin_controls()
        self.assertEqual(observations[1]['observed'], 'rejected')


if __name__ == '__main__':
    unittest.main()
