import time
import unittest

from helpers import UDIDS, SimqCase

DEST_WARNING = 'does not use the id of your pool simulator'


class RunTests(SimqCase):
    def hold(self, expires=600):
        state = self.state()
        state['sims'][0].update(holder='agent-a', expires=time.time() + expires)
        self.seed(**state)

    def test_test_without_lease_or_destination_stops(self):
        for action in ('test', 'test-without-building'):
            result = self.simq('run', '--', 'xcodebuild', '-scheme', 'App', action)
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertIn('you hold no simulator', result.stderr)
            self.assertIn("Run 'simq sim acquire' first", result.stderr)
            self.assertIn('pass -destination yourself', result.stderr)
            self.assertIsNone(self.xcodebuild_args())
            self.assertEqual(self.history(), [])
            self.assertEqual(self.state()['running'], [])
            self.assertEqual(self.state()['waiting'], [])

    def test_test_without_lease_stops_before_waiting_for_slot(self):
        self.seed(builds=0)
        result = self.simq('run', '--timeout', '2', '--', 'xcrun', 'xcodebuild', 'test')
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertNotIn('waiting for', result.stderr)

    def test_test_with_expired_lease_stops_and_saves_the_expiry(self):
        self.hold(expires=-1)
        result = self.simq('run', '--', 'xcodebuild', 'test')
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn('lease of simq-1 by agent-a expired', result.stderr)
        self.assertIsNone(self.state()['sims'][0]['holder'])
        self.assertIsNone(self.xcodebuild_args())

    def test_test_without_lease_with_destination_runs(self):
        result = self.simq('run', '--', 'xcodebuild', 'test', '-destination', 'platform=macOS')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn(DEST_WARNING, result.stderr)
        self.assertEqual(self.xcodebuild_args(),
                         ['test', '-destination', 'platform=macOS', '-parallel-testing-enabled', 'NO'])

    def test_build_without_lease_warns_and_runs(self):
        for cmd in (['xcodebuild', '-scheme', 'App', 'build'], ['xcodebuild', '-scheme', 'App']):
            result = self.simq('run', '--', *cmd)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('you hold no simulator, so no -destination was added', result.stderr)
            self.assertIn('if this build needs a simulator', result.stderr)
            self.assertEqual(self.xcodebuild_args(), cmd[1:])

    def test_list_without_lease_runs_without_warning(self):
        result = self.simq('run', '--', 'xcodebuild', '-list')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn('warning', result.stderr)
        self.assertEqual(len(self.history()), 1)

    def test_held_sim_is_injected(self):
        self.hold()
        result = self.simq('run', '--', 'xcrun', 'xcodebuild', 'test')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn('warning', result.stderr)
        self.assertEqual(self.xcodebuild_args(),
                         ['test', '-parallel-testing-enabled', 'NO', '-destination', f'id={UDIDS[0]}'])

    def test_option_value_named_like_an_action_is_not_an_action(self):
        result = self.simq('run', '--', 'xcodebuild', '-scheme', 'test', 'build')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('no -destination was added', result.stderr)
        self.assertEqual(self.xcodebuild_args(), ['-scheme', 'test', 'build'])
        self.hold()
        result = self.simq('run', '--', 'xcodebuild', '-configuration', 'test', 'build')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.xcodebuild_args(), ['-configuration', 'test', 'build', '-destination', f'id={UDIDS[0]}'])
        result = self.simq('run', '--', 'xcodebuild', '-list', '-derivedDataPath', 'build')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn('added:', result.stderr)

    def test_xcrun_forms_are_detected(self):
        full_path = str(self.stubs / 'xcrun')
        result = self.simq('run', '--', full_path, 'xcodebuild', 'test')
        self.assertEqual(result.returncode, 2, result.stderr)
        self.hold()
        added = f'added: -parallel-testing-enabled NO -destination id={UDIDS[0]}'
        for prefix in ([full_path], ['xcrun', '--sdk', 'iphonesimulator'], ['xcrun', '-v']):
            result = self.simq('run', '--', *prefix, 'xcodebuild', 'test')
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(added, result.stderr, prefix)
        result = self.simq('run', '--', 'xcrun', '--find', 'xcodebuild')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn('added:', result.stderr)

    def test_child_exit_3_is_forwarded(self):
        result = self.simq('run', '--', 'sh', '-c', 'exit 3')
        self.assertEqual(result.returncode, 3)
        self.assertNotIn('timed out', result.stderr)
        self.assertEqual(self.history()[-1]['exit'], 3)
        self.hold()
        self.assertEqual(self.simq('run', '--', 'xcodebuild', 'test', STUB_EXIT='3').returncode, 3)

    def test_parallel_testing_yes_warns_and_is_kept(self):
        self.hold()
        result = self.simq('run', '--', 'xcodebuild', 'test', '-parallel-testing-enabled', 'YES')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('-parallel-testing-enabled YES clones extra simulators outside the pool', result.stderr)
        self.assertEqual(self.xcodebuild_args(),
                         ['test', '-parallel-testing-enabled', 'YES', '-destination', f'id={UDIDS[0]}'])
        result = self.simq('run', '--', 'xcodebuild', 'test', '-parallel-testing-enabled', 'NO')
        self.assertNotIn('clones extra simulators', result.stderr)

    def test_destination_warnings(self):
        self.hold()
        cases = [
            ('platform=iOS Simulator,name=iPhone 17', True),
            ('platform=iOS Simulator,name=simq-1', True),
            (f'platform=iOS Simulator,id={UDIDS[1]}', True),
            (f'id={UDIDS[2]}', True),
            (f'id={UDIDS[1].lower()}', True),
            ('platform=macOS', False),
            ('id=00008110-001A2B3C4D5E6F70', False),
            (f'id={UDIDS[0]}', False),
            (f'platform=iOS Simulator,id={UDIDS[0]}', False),
        ]
        for dest, warns in cases:
            with self.subTest(dest=dest):
                result = self.simq('run', '--', 'xcodebuild', 'build', '-destination', dest)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(DEST_WARNING in result.stderr, warns, result.stderr)
                self.assertEqual(self.xcodebuild_args(), ['build', '-destination', dest])

    def test_destination_warning_checks_every_flag(self):
        self.hold()
        result = self.simq('run', '--', 'xcodebuild', 'build', '-destination', 'platform=macOS',
                           '-destination', 'platform=iOS Simulator,name=iPhone 17')
        self.assertEqual(result.stderr.count(DEST_WARNING), 1, result.stderr)
        self.assertIn("'platform=iOS Simulator,name=iPhone 17'", result.stderr)
        self.assertIn('Remove it, and simq adds the simulator you hold.', result.stderr)

    def test_destination_warning_without_lease(self):
        result = self.simq('run', '--', 'xcodebuild', 'test', '-destination', 'platform=iOS Simulator,name=iPhone 17')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(DEST_WARNING, result.stderr)
        self.assertIn("Run 'simq sim acquire' first, then remove it.", result.stderr)


if __name__ == '__main__':
    unittest.main()
