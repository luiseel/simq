import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'skills/simq/bin/simq'

XCRUN = '''#!/bin/sh
echo "$*" >> "$STUB_LOG"
if [ "$1" = simctl ] && [ "$2" = bootstatus ] && [ "$3" = "$STUB_FAIL_BOOT" ]; then
  echo "Unable to boot device in current state" >&2; exit 149
fi
if [ "$1" = simctl ] && [ "$2" = bootstatus ] && [ -n "$STUB_BOOT_HOOK" ]; then sh -c "$STUB_BOOT_HOOK"; fi
if [ "$1" = xcodebuild ]; then shift; exec xcodebuild "$@"; fi
exit 0
'''

XCODEBUILD = '''#!/bin/sh
for a in "$@"; do echo "$a"; done > "$STUB_XCB"
exit "${STUB_EXIT:-0}"
'''

UDIDS = ['AAAAAAAA-0000-0000-0000-000000000001', 'BBBBBBBB-0000-0000-0000-000000000002',
         'CCCCCCCC-0000-0000-0000-000000000003']


def sim(n, **fields):
    return {'name': f'simq-{n + 1}', 'udid': UDIDS[n], 'holder': None, 'expires': 0, **fields}


class SimqCase(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.home = self.base / 'state'
        self.home.mkdir()
        stubs = self.base / 'stubs'
        stubs.mkdir()
        for name, body in (('xcrun', XCRUN), ('xcodebuild', XCODEBUILD)):
            (stubs / name).write_text(body)
            (stubs / name).chmod(0o755)
        self.log_file = self.base / 'xcrun.log'
        self.xcb_file = self.base / 'xcodebuild.args'
        self.stubs = stubs
        self.env = dict(os.environ, SIMQ_HOME=str(self.home), SIMQ_AGENT='agent-a',
                        PATH=f'{stubs}{os.pathsep}{os.environ["PATH"]}',
                        STUB_LOG=str(self.log_file), STUB_XCB=str(self.xcb_file), STUB_FAIL_BOOT='', STUB_BOOT_HOOK='')
        self.seed()

    def seed(self, sims=None, **extra):
        sims = sims if sims is not None else [sim(n) for n in range(len(UDIDS))]
        state = dict(builds=2, lease_minutes=30, idle_minutes=0, sims=sims, running=[], waiting=[])
        state.update(extra)
        (self.home / 'state.json').write_text(json.dumps(state))

    def state(self):
        return json.loads((self.home / 'state.json').read_text())

    def simq(self, *args, **env):
        return subprocess.run([sys.executable, str(SOURCE), *args], cwd=self.base,
                              env=dict(self.env, **env), capture_output=True, text=True, timeout=30)

    def xcrun_calls(self):
        return self.log_file.read_text().splitlines() if self.log_file.exists() else []

    def xcodebuild_args(self):
        return self.xcb_file.read_text().splitlines() if self.xcb_file.exists() else None

    def history(self):
        path = self.home / 'history.jsonl'
        return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []
