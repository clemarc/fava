"""Issue delivery is limited to an adopted policy and a single product issue."""
import unittest
from unittest.mock import patch

import sdd


class IssueDelivery(unittest.TestCase):
    def check(self, target='main', branch='issue/12', adopted=True,
              message='Change\n\nIssue: #12', paths=('Fava/App.swift',)):
        return sdd.issue_errors('12', target, branch, adopted, [
            ('source', 'Test\n\nIssue: #12', ['FavaTests/Test.swift']),
            ('head', message, paths)])

    def test_product_pr_and_main_merge(self):
        self.assertEqual([], self.check())
        self.assertEqual([], self.check(branch=None, paths=['Fava.xcodeproj/project.pbxproj',
                                                           'FavaUITests/Test.swift']))

    def test_legacy_and_untrusted_bases(self):
        for branch in ('prepare/r3.5', 'task/r3.5/t1', 'milestone/r3.5', 'issue/13'):
            self.assertTrue(self.check(branch=branch))
        self.assertTrue(self.check(target='milestone/r3.5'))
        self.assertTrue(self.check(adopted=False))

    def test_all_commits_must_match(self):
        for message in ('', 'Issue: #13', 'Issue: #12\nTask: T001',
                        'Issue: #12\nIssue: #12', 'Issue: #12\n\nprose'):
            self.assertTrue(self.check(message=message))
        self.assertTrue(sdd.issue_errors('12', 'main', None, True, [
            ('source', 'Issue: #13', ['Fava/App.swift']),
            ('merge', 'Issue: #12', ['Fava/App.swift'])]))

    def test_mixed_or_unknown_paths(self):
        for path in ('specs/feature/spec.md', 'AGENTS.md', '.github/workflows/a.yml',
                     'Fava-other/a', 'tools/other'):
            self.assertTrue(self.check(paths=['Fava/App.swift', path]))

    def test_legacy_falls_through(self):
        with patch('sdd.git', return_value='SDD-Type: process'):
            self.assertIsNone(sdd.issue_range('.', 'base', 'head', ['head'], ('main', 'governance/test')))
