"""Test the handoff from simulator reports to the background publisher."""
import json
import os
from pathlib import Path
import tempfile
import unittest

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
