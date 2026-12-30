"""Test the handoff from simulator reports to the background publisher."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import mac_reporter

from mac_queue import drain, submit
from test_mac_gate import check_run, HEAD


class MacQueueTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.inbox = Path(temp.name) / 'inbox'
        self.state = Path(temp.name) / 'state'
        self.inbox.mkdir()
        self.state.mkdir()
        self.report = json.loads(check_run()['output']['text'])

    def test_passing_report_reaches_publisher_once(self):
        submit(self.inbox, 'governance/64-mac-ci', self.report)
        seen = []
        publish = lambda branch, report: seen.append((branch, report))
        drain(self.inbox, self.state, os.getuid(), publish)
        drain(self.inbox, self.state, os.getuid(), publish)
        self.assertEqual(seen, [('governance/64-mac-ci', self.report)])
        self.assertTrue((self.state / f"{HEAD}-{self.report['base']}.json").exists())

    def test_untrusted_files_and_incomplete_reports_never_reach_publisher(self):
        report_file = self.state / 'sample.json'
        report_file.write_text(json.dumps({'branch': 'main', 'report': self.report}))
        (self.inbox / f'{HEAD}.json').symlink_to(report_file)
        drain(self.inbox, self.state, os.getuid(), lambda *_: self.fail('published a symlink'))

        self.report['devices'].pop('iPad')
        with self.assertRaisesRegex(ValueError, 'both simulator families'):
            submit(self.inbox, 'main', self.report)

    def test_stale_head_is_retired_but_temporary_failure_can_retry(self):
        branch = 'governance/64-mac-ci-rehearsal'
        submit(self.inbox, branch, self.report)

        with patch.object(mac_reporter, 'api', side_effect=OSError('temporarily offline')):
            drain(self.inbox, self.state, os.getuid(), mac_reporter.publish_evidence)

        with patch.object(mac_reporter, 'api', return_value={'object': {'sha': 'b' * 40}}) as api:
            drain(self.inbox, self.state, os.getuid(), mac_reporter.publish_evidence)
            drain(self.inbox, self.state, os.getuid(), mac_reporter.publish_evidence)
        self.assertEqual(api.call_count, 1)

        other_branch = 'governance/64-another-branch'
        submit(self.inbox, other_branch, self.report)
        publish = Mock(return_value='https://github.com/clemarc/fava/runs/42')
        drain(self.inbox, self.state, os.getuid(), publish)
        publish.assert_called_once_with(other_branch, self.report)

    def test_deleted_branch_and_advanced_target_are_retired(self):
        for branch, responses in (
            ('issue/65', [mac_reporter.GitHubApiError('GET', 404)]),
            ('issue/66', [
                {'object': {'sha': HEAD}},
                {'commit': {'verification': {'verified': True, 'reason': 'valid'}}},
                {'object': {'sha': 'd' * 40}},
            ]),
        ):
            with self.subTest(branch=branch):
                submit(self.inbox, branch, self.report)
                with patch.object(mac_reporter, 'api', side_effect=responses) as api:
                    drain(self.inbox, self.state, os.getuid(), mac_reporter.publish_evidence)
                    drain(self.inbox, self.state, os.getuid(), mac_reporter.publish_evidence)
                self.assertEqual(api.call_count, len(responses))
