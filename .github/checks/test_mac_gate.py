"""Exercise the Mac evidence decision used by ci-required."""
from contextlib import redirect_stdout
import io
import json
import unittest

import aggregate


HEAD = 'a' * 40
BASE = 'b' * 40
TREE = 'c' * 40
APP_ID = 1234
CHECK = 'Fava Mac simulators'
OUTCOMES = {'sdd': 'success', 'tooling': 'success', 'changes': 'success',
            'native': 'success', 'state': 'required'}


def check_run():
    report = {
        'version': 1, 'head': HEAD, 'base': BASE, 'tree': TREE,
        'xcode': '26.6', 'build': '17G42',
        'devices': {
            'iPhone': {'name': 'iPhone 17', 'os': '26.6', 'unit': 12, 'ui': 3},
            'iPad': {'name': 'iPad Air', 'os': '26.6', 'unit': 12, 'ui': 3},
        },
    }
    return {'id': 42, 'app': {'id': APP_ID}, 'name': CHECK, 'head_sha': HEAD,
            'status': 'completed', 'conclusion': 'success',
            'output': {'text': json.dumps(report)}}


class MacGateTests(unittest.TestCase):
    def test_requires_hosted_and_current_mac_evidence_in_rehearsal(self):
        mac = lambda: ([check_run()], APP_ID, HEAD, BASE, TREE)
        with redirect_stdout(io.StringIO()):
            aggregate.evaluate(OUTCOMES, mac)
            with self.assertRaisesRegex(ValueError, 'failed/cancelled'):
                aggregate.evaluate(OUTCOMES | {'native': 'cancelled'}, mac)

    def test_rejects_an_invalid_check_and_accepts_evidence_added_later(self):
        def passes(runs):
            with redirect_stdout(io.StringIO()):
                try:
                    aggregate.evaluate(OUTCOMES, lambda: (runs, APP_ID, HEAD, BASE, TREE))
                except ValueError:
                    return False
            return True

        self.assertFalse(passes([]))
        self.assertFalse(passes([check_run() | {'app': {'id': 1235}}]))
        for conclusion in ('failure', 'cancelled', 'skipped', None):
            with self.subTest(conclusion=conclusion):
                self.assertFalse(passes([
                    check_run(), check_run() | {'id': 43, 'conclusion': conclusion},
                ]))
        self.assertFalse(passes([check_run() | {'head_sha': BASE}]))
        for field in ('head', 'base', 'tree', 'xcode', 'devices'):
            with self.subTest(field=field):
                run = check_run()
                evidence = json.loads(run['output']['text'])
                evidence.pop(field)
                run['output']['text'] = json.dumps(evidence)
                self.assertFalse(passes([run]))
        for family in ('iPhone', 'iPad'):
            for suite in ('unit', 'ui'):
                with self.subTest(family=family, suite=suite):
                    run = check_run()
                    evidence = json.loads(run['output']['text'])
                    evidence['devices'][family][suite] = 0
                    run['output']['text'] = json.dumps(evidence)
                    self.assertFalse(passes([run]))
        self.assertTrue(passes([check_run()]))

    def test_main_reuses_only_the_equal_tree_from_the_associated_merged_pr(self):
        def result(repo, head):
            if head == HEAD:
                return {'sha': HEAD, 'parents': [{'sha': BASE}, {'sha': tested}],
                        'commit': {'tree': {'sha': TREE}}}
            return {'sha': tested, 'commit': {'tree': {'sha': tested_tree}}}

        tested = 'd' * 40
        tested_tree = TREE
        repo = 'clemarc/fava'
        pr = {'merge_commit_sha': HEAD, 'merged_at': '2026-12-29T19:00:00Z',
              'head': {'sha': tested, 'repo': {'full_name': repo}},
              'base': {'ref': 'main', 'repo': {'full_name': repo}}}
        self.assertEqual(aggregate.tested_revision(repo, HEAD, BASE, [pr], result), tested)
        self.assertIsNone(aggregate.tested_revision(repo, HEAD, BASE, [], result))
        self.assertIsNone(aggregate.tested_revision(repo, HEAD, BASE, [pr | {'merge_commit_sha': tested}], result))
        tested_tree = 'e' * 40
        self.assertIsNone(aggregate.tested_revision(repo, HEAD, BASE, [pr], result))
