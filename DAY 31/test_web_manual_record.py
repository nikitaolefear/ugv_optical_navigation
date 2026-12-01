"""The service recorder stores a long RELEASE and the APPLY after it.

It does not send a command and does not open a connection.
"""
import ast
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / 'web_manual_record.py'
spec = importlib.util.spec_from_file_location('web_manual_record', SOURCE)
record = importlib.util.module_from_spec(spec)
spec.loader.exec_module(record)
ServiceRecord = record.ServiceRecord


class LongServiceRelease(unittest.TestCase):
    def test_twenty_seconds_of_release_then_apply_is_kept(self):
        record = ServiceRecord()
        record.add(0.0, {'service_mode': 'WEB_MANUAL', 'command': 'APPLY',
                         'permit': 'BENCH_READY', 'pwm': [999, 999],
                         'release_blocker': None}, link=True)
        clock = 0.5
        while clock <= 20.0:
            record.add(clock, {'service_mode': 'WEB_MANUAL', 'command': 'RELEASE',
                               'permit': 'BENCH_RELEASE', 'pwm': [2000, 2000],
                               'release_blocker': 'ALREADY_REQUESTED'}, link=True)
            clock += 0.5
        record.add(20.5, {'service_mode': 'WEB_MANUAL', 'command': 'APPLY',
                          'permit': 'BENCH_READY', 'pwm': [999, 999],
                          'release_blocker': None}, link=True)
        self.assertGreater(record.release_span_s(), 15.0)
        self.assertTrue(record.covers_long_release())
        self.assertEqual(record.rows[0]['command'], 'APPLY')
        self.assertEqual(record.rows[-1]['pwm'], [999, 999])
        self.assertTrue(all(row['link'] for row in record.rows))

    def test_a_short_release_does_not_count_as_the_long_record(self):
        record = ServiceRecord()
        record.add(0.0, {'command': 'RELEASE', 'pwm': [2000, 2000]}, link=True)
        record.add(10.0, {'command': 'RELEASE', 'pwm': [2000, 2000]}, link=True)
        record.add(10.5, {'command': 'APPLY', 'pwm': [999, 999]}, link=True)
        self.assertFalse(record.covers_long_release())

    def test_a_lost_link_is_visible_and_does_not_invent_release(self):
        record = ServiceRecord()
        record.add(0.0, None, link=False)
        self.assertIsNone(record.rows[0]['command'])
        self.assertFalse(record.rows[0]['link'])
        self.assertFalse(record.covers_long_release())

    def test_samples_across_loss_do_not_prove_continuous_release(self):
        recorder = ServiceRecord()
        status = {'service_mode': 'WEB_MANUAL', 'command': 'RELEASE',
                  'permit': 'BENCH_RELEASE', 'pwm': [2000, 2000]}
        for index in range(41):
            recorder.add(index / 2, status, link=index != 20)
        recorder.add(20.5, {**status, 'command': 'APPLY', 'pwm': [999, 999]}, link=True)
        self.assertFalse(recorder.covers_long_release())

    def test_missing_samples_do_not_prove_continuous_release(self):
        recorder = ServiceRecord()
        status = {'service_mode': 'WEB_MANUAL', 'command': 'RELEASE',
                  'permit': 'BENCH_RELEASE', 'pwm': [2000, 2000]}
        recorder.add(0, status, link=True)
        recorder.add(16, status, link=True)
        recorder.add(16.5, {**status, 'command': 'APPLY', 'pwm': [999, 999]}, link=True)
        self.assertFalse(recorder.covers_long_release())

    def test_the_module_has_no_command_or_network_path(self):
        tree = ast.parse(SOURCE.read_text(encoding='utf-8'))
        names = {node.name for node in ast.walk(tree) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}
        self.assertNotIn('release', names)
        self.assertNotIn('apply', names)
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(alias.name.split('.')[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module.split('.')[0])
        self.assertTrue(imported.isdisjoint({'socket', 'urllib', 'requests', 'http'}))


if __name__ == '__main__':
    unittest.main(verbosity=2)
