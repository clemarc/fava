"""Synthetic xcresult evidence at the reporter's input boundary."""
import unittest

from mac_reporter import simulator_result


def result_bundle():
    return {
        'devices': [{'deviceName': 'Synthetic label', 'modelName': 'iPhone 17', 'osVersion': '26.6',
                     'platform': 'iOS Simulator'}],
        'testNodes': [{'nodeType': 'Test Plan', 'children': [
            {'nodeType': 'Unit test bundle', 'name': 'FavaTests',
             'children': [{'nodeType': 'Test Suite', 'children': [
                 {'nodeType': 'Test Case', 'result': 'Passed'},
                 {'nodeType': 'Test Case', 'result': 'Skipped'},
             ]}]},
            {'nodeType': 'UI test bundle', 'name': 'FavaUITests',
             'children': [{'nodeType': 'Test Case', 'result': 'Passed'}]},
        ]}],
    }


class MacReporterTests(unittest.TestCase):
    def test_reports_passing_unit_and_ui_tests_from_the_actual_destination(self):
        self.assertEqual(simulator_result(result_bundle(), 'iPhone'),
                         {'name': 'iPhone 17', 'os': '26.6', 'unit': 1, 'ui': 1})

    def test_requires_real_passes_from_both_suites_and_the_requested_family(self):
        with self.assertRaisesRegex(ValueError, 'iPad simulator'):
            simulator_result(result_bundle(), 'iPad')
        for result in ('Failed', 'Skipped'):
            with self.subTest(result=result):
                bundle = result_bundle()
                bundle['testNodes'][0]['children'][1]['children'][0]['result'] = result
                with self.assertRaises(ValueError):
                    simulator_result(bundle, 'iPhone')
