import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


SOURCE = Path(__file__).resolve().parents[1] / 'skills/simq/bin/simq'


class UpdateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.env = dict(os.environ, SIMQ_HOME=str(self.base / 'state'),
                        GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull,
                        GIT_TERMINAL_PROMPT='0')
        self.origin = self.base / 'origin'
        self.seed = self.base / 'seed'
        self.clone = self.base / 'clone'
        self.git(self.base, 'init', '--bare', str(self.origin))
        self.git(self.base, 'clone', str(self.origin), str(self.seed))
        script = self.seed / 'skills/simq/bin/simq'
        script.parent.mkdir(parents=True)
        shutil.copy2(SOURCE, script)
        self.commit(self.seed, 'initial')
        self.git(self.seed, 'push', '-u', 'origin', 'HEAD')
        self.git(self.base, 'clone', str(self.origin), str(self.clone))
        self.link = self.base / 'simq'
        self.link.symlink_to(self.clone / 'skills/simq/bin/simq')

    def git(self, cwd, *args):
        result = subprocess.run(['git', '-C', str(cwd), *args], env=self.env,
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def commit(self, repo, message):
        self.git(repo, 'add', '.')
        self.git(repo, '-c', 'user.name=Test', '-c', 'user.email=test@example.com',
                 '-c', 'commit.gpgsign=false', 'commit', '-m', message)

    def update(self, script=None, env=None):
        result = subprocess.run([sys.executable, str(script or self.link), 'update'],
                                cwd=self.base, env=env or self.env, capture_output=True, text=True)
        self.assertFalse((self.base / 'state').exists())
        return result

    def upstream_change(self):
        (self.seed / 'new-file').write_text('upstream')
        self.commit(self.seed, 'upstream change')
        self.git(self.seed, 'push')

    def test_updates_installed_clone_through_symlink_from_unrelated_directory(self):
        self.upstream_change()
        result = self.update()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.clone / 'new-file').read_text(), 'upstream')
        self.assertEqual(self.git(self.clone, 'rev-parse', 'HEAD'),
                         self.git(self.seed, 'rev-parse', 'HEAD'))

    def test_already_current(self):
        before = self.git(self.clone, 'rev-parse', 'HEAD')
        self.assertEqual(self.update().returncode, 0)
        self.assertEqual(self.git(self.clone, 'rev-parse', 'HEAD'), before)

    def test_refuses_dirty_tracked_and_untracked_files_before_fetch(self):
        self.upstream_change()
        before = self.git(self.clone, 'rev-parse', 'origin/HEAD')
        for filename in ('untracked', 'skills/simq/bin/simq'):
            path = self.clone / filename
            original = path.read_bytes() if path.exists() else None
            path.write_bytes((original or b'') + b'\n# local change\n')
            result = self.update()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('local changes', result.stderr)
            self.assertEqual(self.git(self.clone, 'rev-parse', 'origin/HEAD'), before)
            if original is None:
                path.unlink()
            else:
                path.write_bytes(original)

    def test_refuses_divergence_even_with_rebase_config(self):
        self.upstream_change()
        (self.clone / 'local-file').write_text('local')
        self.commit(self.clone, 'local change')
        self.git(self.clone, 'config', 'pull.rebase', 'true')
        before = self.git(self.clone, 'rev-parse', 'HEAD')
        self.assertNotEqual(self.update().returncode, 0)
        self.assertEqual(self.git(self.clone, 'rev-parse', 'HEAD'), before)

    def test_missing_upstream(self):
        self.git(self.clone, 'branch', '--unset-upstream')
        result = self.update()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('upstream tracking branch', result.stderr)

    def test_unreachable_origin(self):
        self.git(self.clone, 'remote', 'set-url', 'origin', str(self.base / 'absent'))
        result = self.update()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('fatal:', result.stderr)

    def test_noncheckout_installation(self):
        copied = self.base / 'installed/skills/simq/bin/simq'
        copied.parent.mkdir(parents=True)
        shutil.copy2(SOURCE, copied)
        result = self.update(copied)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('through their installer', result.stderr)

    def test_untracked_script_in_unrelated_repository(self):
        unrelated = self.base / 'unrelated'
        self.git(self.base, 'init', str(unrelated))
        script = unrelated / 'skills/simq/bin/simq'
        script.parent.mkdir(parents=True)
        shutil.copy2(SOURCE, script)
        result = self.update(script)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('through their installer', result.stderr)

    def test_missing_git(self):
        result = self.update(env=dict(self.env, PATH=str(self.base / 'empty-path')))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Git is required', result.stderr)

    def test_worktree_installation(self):
        worktree = self.base / 'worktree'
        self.git(self.clone, 'worktree', 'add', '--track', '-b', 'worktree',
                 str(worktree), 'origin/HEAD')
        self.upstream_change()
        result = self.update(worktree / 'skills/simq/bin/simq')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((worktree / 'new-file').exists())


if __name__ == '__main__':
    unittest.main()
