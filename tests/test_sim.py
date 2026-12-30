import json
import re
import shlex
import sys
import time
import unittest

from helpers import ROOT, UDIDS, SimqCase, sim


class AcquireTests(SimqCase):
    def test_boot_failure_releases_lease_and_retry_gets_another_sim(self):
        self.seed(sims=[sim(0, released_at=time.time()), sim(1)], idle_minutes=10)
        result = self.simq('sim', 'acquire', STUB_FAIL_BOOT=UDIDS[0])
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, '')
        for text in ('simq-1', UDIDS[0], 'Unable to boot device in current state', 'lease was released',
                     "simq sim acquire' again", 'tell the user'):
            self.assertIn(text, result.stderr)
        self.assertNotIn('destroy', result.stderr)
        saved = self.state()['sims'][0]
        self.assertIsNone(saved['holder'])
        self.assertEqual(saved['expires'], 0)
        self.assertNotIn('released_at', saved)
        self.assertIs(saved['boot_failed'], True)
        self.assertIn(f'simctl shutdown {UDIDS[0]}', self.xcrun_calls())

        again = self.simq('sim', 'acquire')
        self.assertEqual(again.returncode, 0, again.stderr)
        self.assertEqual(again.stdout.strip(), UDIDS[1])

    def test_boot_failure_on_held_sim_releases_it(self):
        self.seed(sims=[sim(0, holder='agent-a', expires=time.time() + 600), sim(1)])
        result = self.simq('sim', 'acquire', STUB_FAIL_BOOT=UDIDS[0])
        self.assertEqual(result.returncode, 1)
        self.assertIn('lease was released', result.stderr)
        self.assertIsNone(self.state()['sims'][0]['holder'])
        self.assertEqual(self.simq('sim', 'acquire').stdout.strip(), UDIDS[1])

    def test_successful_boot_clears_failure_mark(self):
        self.seed(sims=[sim(0, boot_failed=True)])
        result = self.simq('sim', 'acquire')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), UDIDS[0])
        saved = self.state()['sims'][0]
        self.assertEqual(saved['holder'], 'agent-a')
        self.assertNotIn('boot_failed', saved)

    def test_same_name_second_acquire_gets_hint(self):
        first = self.simq('sim', 'acquire')
        second = self.simq('sim', 'acquire')
        self.assertEqual(first.stdout, second.stdout)
        self.assertNotIn('already hold', first.stderr)
        self.assertIn("you already hold simq-1 as 'agent-a'", second.stderr)
        self.assertIn('another agent shares your name. Set SIMQ_AGENT.', second.stderr)

    def test_other_name_gets_other_sim(self):
        self.assertEqual(self.simq('sim', 'acquire').stdout.strip(), UDIDS[0])
        self.assertEqual(self.simq('sim', 'acquire', SIMQ_AGENT='agent-b').stdout.strip(), UDIDS[1])


    def test_lease_lost_during_boot_fails(self):
        steal = self.base / 'steal.py'
        steal.write_text("import json, sys\n"
                         "s = json.load(open(sys.argv[1]))\n"
                         "s['sims'][0].update(holder='agent-b', expires=4102444800)\n"
                         "json.dump(s, open(sys.argv[1], 'w'))\n")
        result = self.simq('sim', 'acquire', STUB_BOOT_HOOK=shlex.join([sys.executable, str(steal), str(self.home / 'state.json')]))
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(result.stdout, '')
        self.assertIn('your lease of simq-1 ended while it booted', result.stderr)
        self.assertIn("Run 'simq sim acquire' again", result.stderr)
        self.assertEqual(self.state()['sims'][0]['holder'], 'agent-b')
        self.assertNotIn(f'simctl shutdown {UDIDS[0]}', self.xcrun_calls())

    def test_missing_xcrun_releases_lease_without_traceback(self):
        empty = self.base / 'empty'
        empty.mkdir()
        result = self.simq('sim', 'acquire', PATH=str(empty))
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertNotIn('Traceback', result.stderr)
        self.assertIn('xcrun was not found on the PATH', result.stderr)
        self.assertIn('lease was released', result.stderr)
        self.assertIsNone(self.state()['sims'][0]['holder'])


class VersionTests(SimqCase):
    def test_versions_match(self):
        cli = self.simq('version').stdout.split()[-1]
        plugin = json.loads((ROOT / '.claude-plugin/plugin.json').read_text())['version']
        skill = re.search(r'describes simq (\d+\.\d+\.\d+)', (ROOT / 'skills/simq/SKILL.md').read_text())
        self.assertIsNotNone(skill, 'SKILL.md must name the simq version it describes')
        self.assertEqual(cli, plugin)
        self.assertEqual(cli, skill.group(1))


if __name__ == '__main__':
    unittest.main()
