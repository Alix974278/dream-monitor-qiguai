"""Retain every v2.5 baseline apart from the explicitly listed v2.7 handoff files."""
import hashlib,json,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

class V25PreservationTests(unittest.TestCase):
    def test_backend_and_timed_ui_with_declared_v28_changes(self):
        baseline=json.loads((ROOT/'V24_BACKEND_BASELINE.json').read_text(encoding='utf-8'))
        handoff=json.loads((ROOT/'V28_VERIFICATION_BASELINE.json').read_text(encoding='utf-8'))
        self.assertEqual(set(handoff['files']), {
            'autosign.py', 'gui_server.py', 'monitor.py', 'precision/signup.py', 'users.py',
            'verification.py', 'ui/app.js', 'ui/index.html', 'ui/app.css', 'dmclient.py'
        })
        for file,digest in (baseline['backend_files'] | handoff['files']).items():
            with self.subTest(file=file):
                self.assertEqual(hashlib.sha256((ROOT/file).read_bytes()).hexdigest(),digest)
        spec=baseline['timed_ui_section']
        app=(ROOT/'ui/app.js').read_text(encoding='utf-8')
        section=app[app.index(spec['start']):app.index(spec['end'])]
        self.assertEqual(hashlib.sha256(section.encode()).hexdigest(),handoff['timed_ui_section'])
