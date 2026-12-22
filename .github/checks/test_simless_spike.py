import json
from pathlib import Path
import tempfile
import unittest

import simless_spike as spike

SOURCE = '''import XCTest
@MainActor
final class RunTests: XCTestCase {
    final class Reader: WorkoutReading { func testHelper(value: Int) {} }
    func testOne() {}
    func testTwo() async throws {}
    private func helper() {}
}
'''
EXPECTED = {'FavaTests/RunTests/testOne', 'FavaTests/RunTests/testTwo'}


def result(**statuses):
    return {'ok': True, 'tests': {f'FavaTests/RunTests/{k}': v if isinstance(v, dict) else {'status': v} for k, v in statuses.items()}}


class Discovery(unittest.TestCase):
    def test_reads_every_test_method_and_ignores_helpers(self):
        with tempfile.TemporaryDirectory() as root:
            folder = Path(root) / 'FavaTests'; folder.mkdir()
            (folder / 'RunTests.swift').write_text(SOURCE)
            self.assertEqual(spike.expected_tests(Path(root), 'FavaTests'), EXPECTED)

    def test_a_target_without_tests_is_an_error(self):
        with tempfile.TemporaryDirectory() as root:
            (Path(root) / 'FavaTests').mkdir()
            with self.assertRaises(ValueError): spike.expected_tests(Path(root), 'FavaTests')

    def test_finds_the_current_fava_suites(self):
        root = Path(__file__).resolve().parents[2]
        self.assertGreaterEqual(len(spike.expected_tests(root, 'FavaTests')), 28)
        self.assertGreaterEqual(len(spike.expected_tests(root, 'FavaUITests')), 13)


class Compatibility(unittest.TestCase):
    def test_only_annotates_test_classes_once(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / 'FavaUITests/AppUITests.swift'; path.parent.mkdir()
            source = 'import XCTest\n\nfinal class AppUITests: XCTestCase {\n    func testOne() { XCTAssertTrue(false) }\n}\n'
            path.write_text(source)
            self.assertEqual(spike.compatible(Path(root)), ['FavaUITests/AppUITests.swift: @MainActor on the test class'])
            self.assertEqual(path.read_text(), source.replace('final class', '@MainActor final class'))
            self.assertEqual(spike.compatible(Path(root)), [])
            self.assertEqual(spike.expected_tests(Path(root), 'FavaUITests'), {'FavaUITests/AppUITests/testOne'})


class Verdict(unittest.TestCase):
    def test_all_expected_tests_passing_is_the_only_success(self):
        report = spike.evaluate(EXPECTED, result(testOne='passed', testTwo='passed'))
        self.assertTrue(report['ok']); self.assertEqual(report['counts']['passed'], 2)
        self.assertEqual(report['executed'], 2)

    def test_ids_with_parentheses_are_the_same_test(self):
        self.assertTrue(spike.evaluate(EXPECTED, {'tests': {t + '()': {'status': 'passed'} for t in EXPECTED}})['ok'])

    def test_every_other_status_fails(self):
        # simless exits 0 for flaky, excluded, simulator-only and skipped tests.
        for status in ['failed', 'crashed', 'flaky', 'skipped', 'excluded', 'simulator-only', 'not-built', 'not-run', 'new-status']:
            with self.subTest(status):
                report = spike.evaluate(EXPECTED, result(testOne='passed', testTwo=status))
                self.assertFalse(report['ok']); self.assertIn('FavaTests/RunTests/testTwo', report['problems'])

    def test_missing_empty_and_unexpected_results_fail(self):
        self.assertFalse(spike.evaluate(EXPECTED, None)['ok'])
        self.assertFalse(spike.evaluate(EXPECTED, {'ok': True, 'tests': {}})['ok'])
        self.assertFalse(spike.evaluate(set(), {'ok': True, 'tests': {}})['ok'])
        missing = spike.evaluate(EXPECTED, result(testOne='passed'))
        self.assertFalse(missing['ok']); self.assertEqual(missing['counts']['missing'], 1)
        extra = spike.evaluate(EXPECTED, result(testOne='passed', testTwo='passed', testThree='passed'))
        self.assertFalse(extra['ok']); self.assertEqual(extra['unexpected'], ['FavaTests/RunTests/testThree'])


class Output(unittest.TestCase):
    def test_first_failure_is_recognised_in_simless_and_xcodebuild_output(self):
        for line in ['  FavaUITests/RunLibraryUITests/testA: RunLibraryUITests.swift:12: XCTAssertTrue failed',
                     '/x/FavaTests/RunTests.swift:3: error: -[FavaTests.RunTests testOne] : XCTAssertEqual failed',
                     'error: building FavaUITests for simless failed (log: x)', '/x/RunTests.swift:6:13: error: cannot find x in scope',
                     '  CRASHED: FavaTests/RunTests/testOne: timed out']:
            self.assertTrue(spike.is_failure(line), line)
        for line in ['Running 2 UI test(s) on 1 host(s)', "Test Case '-[FavaTests.RunTests testOne]' passed (0.1 seconds)."]:
            self.assertFalse(spike.is_failure(line), line)

    def test_native_log_yields_one_status_per_test(self):
        log = ("Test Case '-[FavaTests.RunTests testOne]' passed (0.1 seconds).\n"
               "x: error: -[FavaTests.RunTests testTwo] : XCTAssertEqual failed\n"
               "2026-01-01 Test Case '-[FavaTests.RunTests testTwo]' failed (1.5 seconds).\n")
        tests = spike.native_results(log)['tests']
        self.assertEqual(tests['FavaTests/RunTests/testOne'], {'status': 'passed', 'seconds': 0.1})
        self.assertEqual(tests['FavaTests/RunTests/testTwo']['status'], 'failed')

    def test_summary_reports_counts_and_problem_tests(self):
        suites = {'unit': spike.evaluate(EXPECTED, result(testOne='passed', testTwo='flaky'))}
        text = spike.summary({'lane': 'simless', 'suites': suites, 'phases': [{'name': 'up', 'seconds': 12.5, 'exit': 0}], 'cold_seconds': 12.5, 'first_failure_seconds': None, 'ok': False})
        for part in ['| unit | 2 | 2 | 1 |', 'FavaTests/RunTests/testTwo', 'flaky', '| up | 12.5 |', 'FAILED']: self.assertIn(part, text)
        json.dumps(suites)


if __name__ == '__main__': unittest.main()
