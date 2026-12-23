"""scripts/backup.py on a small synthetic repository: round trip, damage, and refusals."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import backup  # noqa: E402

ENV = {**backup.CLEAN_ENV, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
       "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}
STUB = "import pathlib, sys\nsys.exit(pathlib.Path('tampered').exists())\n"


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True,
                          env=ENV).stdout.strip()


class BackupTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.repo, self.dest, self.scratch = (self.tmp / n for n in ("repo", "dest", "scratch"))
        for p in (self.repo, self.dest, self.scratch):
            p.mkdir()
        git(self.repo, "init", "-q", "-b", "main")
        src = self.repo / backup.SOURCE
        src.parent.mkdir(parents=True)
        src.write_bytes(b"<synthetic/>\n")
        self.source_sha = backup.file_sha256(src)
        (self.repo / backup.SOURCE_LOCK).write_text(json.dumps({"files": {src.name: self.source_sha}}))
        (self.repo / "scripts").mkdir()
        for name in backup.VALIDATORS:
            (self.repo / "scripts" / name).write_text(STUB)
        self.commit("first")
        git(self.repo, "tag", "-a", "v0", "-m", "annotated")
        git(self.repo, "checkout", "-q", "-b", "topic/one")
        (self.repo / "a.txt").write_text("a\n")
        self.commit("second")
        git(self.repo, "update-ref", "refs/backup/old/one", "HEAD")
        git(self.repo, "update-ref", "refs/remotes/origin/main", "main")
        git(self.repo, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main")
        git(self.repo, "checkout", "-q", "main")

    def commit(self, message):
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", message)

    def run_cli(self, *args):
        env = {**ENV, "ISLAM_ROOT": str(self.repo), "TMPDIR": str(self.scratch)}
        r = subprocess.run([sys.executable, "-B", str(ROOT / "scripts/backup.py"), *map(str, args)],
                           capture_output=True, text=True, env=env)
        self.assertNotIn("Traceback", r.stderr)
        self.assertEqual(list(self.scratch.iterdir()), [], "temporary files left behind")
        self.assertEqual(list(self.dest.glob(".partial-*")), [], "partial backup left behind")
        return r.returncode, r.stdout + r.stderr

    def make(self):
        rc, out = self.run_cli("create", self.dest)
        self.assertEqual(rc, 0, out)
        (bundle,) = self.dest.glob("islam-*/islam.bundle")
        return bundle

    def edit_manifest(self, bundle, change):
        path = backup.manifest_path(bundle)
        m = json.loads(path.read_text())
        change(m)
        path.write_text(json.dumps(m))

    def test_round_trip_and_manifest(self):
        bundle = self.make()
        raw = backup.manifest_path(bundle).read_text()
        m = json.loads(raw)
        self.assertEqual(set(m["refs"]), {"refs/heads/main", "refs/heads/topic/one", "refs/tags/v0",
                                          "refs/backup/old/one", "refs/remotes/origin/main"})
        for ref, sha in m["refs"].items():
            self.assertEqual(sha, git(self.repo, "rev-parse", ref))
        self.assertEqual(m["quran_source"]["sha256"], self.source_sha)
        self.assertEqual(m["bundle"]["sha256"], backup.file_sha256(bundle))
        self.assertNotIn(str(self.tmp), raw)
        self.assertEqual(self.run_cli("verify", bundle)[0], 0)
        rc, out = self.run_cli("restore-test", bundle)
        self.assertEqual(rc, 0, out)
        self.assertIn("5 refs equal the manifest", out)

    def test_detached_head_on_a_commit_no_ref_holds(self):
        git(self.repo, "checkout", "-q", "--detach")
        (self.repo / "b.txt").write_text("b\n")
        self.commit("only HEAD holds this")
        head = git(self.repo, "rev-parse", "HEAD")
        bundle = self.make()
        self.assertEqual(json.loads(backup.manifest_path(bundle).read_text())["head"], head)
        rc, out = self.run_cli("restore-test", bundle)
        self.assertEqual(rc, 0, out)
        self.assertIn(head[:12], out)

    def test_corrupted_bundle(self):
        bundle = self.make()
        data = bytearray(bundle.read_bytes())
        data[-30] ^= 1
        bundle.write_bytes(data)
        for command in ("verify", "restore-test"):
            rc, out = self.run_cli(command, bundle)
            self.assertEqual(rc, 1, out)
            self.assertIn("sha256", out)
        # even with a manifest rewritten to match, the damaged pack does not restore
        self.edit_manifest(bundle, lambda m: m["bundle"].update(sha256=backup.file_sha256(bundle)))
        self.assertEqual(self.run_cli("restore-test", bundle)[0], 1)

    def test_altered_or_missing_manifest(self):
        bundle = self.make()
        path = backup.manifest_path(bundle)
        good = path.read_text()
        other = git(self.repo, "rev-parse", "topic/one")
        for change in (lambda m: m["refs"].update({"refs/heads/main": other}),
                       lambda m: m["refs"].update({"refs/heads/extra": other}),
                       lambda m: m["refs"].pop("refs/tags/v0"),
                       lambda m: m.update(head=other),
                       lambda m: m.update(refs=["x"]),
                       lambda m: m.pop("quran_source"),
                       lambda m: m["bundle"].update(bytes=1)):
            path.write_text(good)
            self.edit_manifest(bundle, change)
            rc, out = self.run_cli("verify", bundle)
            self.assertEqual(rc, 1, out)
        path.write_text(good)
        self.edit_manifest(bundle, lambda m: m["quran_source"].update(sha256="0" * 64))
        rc, out = self.run_cli("restore-test", bundle)
        self.assertEqual(rc, 1, out)
        self.assertIn("Quran source", out)
        path.write_text("not json")
        self.assertEqual(self.run_cli("verify", bundle)[0], 1)
        path.unlink()
        self.assertEqual(self.run_cli("verify", bundle)[0], 1)

    def test_bundle_without_one_ref_or_without_full_history(self):
        bundle = self.make()
        for revs, message in ((("HEAD", "main", "v0"), "ref(s) differ"),
                              (("HEAD", "topic/one", "^main"), "bundle failed")):
            git(self.repo, "checkout", "-q", "topic/one")
            git(self.repo, "bundle", "create", "-q", str(bundle), *revs)
            self.edit_manifest(bundle, lambda m: m["bundle"].update(
                bytes=bundle.stat().st_size, sha256=backup.file_sha256(bundle)))
            rc, out = self.run_cli("verify", bundle)
            self.assertEqual(rc, 1, out)
            self.assertIn(message, out)

    def test_restore_fails_when_a_restored_validator_fails(self):
        (self.repo / "tampered").write_text("x\n")
        self.commit("a state the validators refuse")
        rc, out = self.run_cli("restore-test", self.make())
        self.assertEqual(rc, 1, out)
        self.assertIn("validate_quran.py fails", out)

    def test_never_overwrites(self):
        bundle = self.make()
        before = bundle.read_bytes()
        when = backup.datetime.datetime.strptime(bundle.parent.name, "islam-%Y%m%dT%H%M%SZ")
        with unittest.mock.patch.object(backup, "ROOT", self.repo):
            with self.assertRaisesRegex(backup.CannotRun, "already exists"):
                backup.create(self.dest, now=when)
        self.assertEqual(bundle.read_bytes(), before)
        self.assertEqual(len(list(self.dest.iterdir())), 1)

    def test_refusals(self):
        inside = self.repo / "build"
        inside.mkdir()
        self.assertEqual(self.run_cli("create", inside)[0], 2)
        self.assertEqual(self.run_cli("create", self.tmp / "absent")[0], 2)
        self.assertEqual(self.run_cli("verify", self.tmp / "absent.bundle")[0], 2)
        self.assertEqual(self.run_cli()[0], 2)
        shallow = self.tmp / "shallow"
        git(self.tmp, "clone", "-q", "--depth", "1", "--branch", "topic/one", f"file://{self.repo}", str(shallow))
        full, self.repo = self.repo, shallow
        rc, out = self.run_cli("create", self.dest)
        self.assertEqual((rc, "shallow" in out), (2, True), out)
        self.repo = full
        grafts = self.repo / ".git/info/grafts"
        grafts.parent.mkdir(exist_ok=True)
        grafts.write_text(git(self.repo, "rev-parse", "HEAD").strip() + "\n")
        rc, out = self.run_cli("create", self.dest)
        self.assertEqual((rc, "grafts" in out), (2, True), out)
        grafts.unlink()
        (self.repo / backup.SOURCE).write_bytes(b"<changed/>\n")
        self.commit("source no longer matches its lock")
        rc, out = self.run_cli("create", self.dest)
        self.assertEqual((rc, "does not match" in out), (2, True), out)
        self.assertEqual(list(self.dest.iterdir()), [])

    def test_uncommitted_work_is_reported(self):
        (self.repo / "new.txt").write_text("x\n")
        rc, out = self.run_cli("create", self.dest)
        self.assertEqual(rc, 0, out)
        self.assertIn("1 uncommitted change(s) are not part of the backup", out)


class GitEnvironmentTests(unittest.TestCase):
    def test_git_variables_of_a_calling_hook_are_dropped(self):
        env = dict(os.environ, GIT_DIR="/nonexistent", ISLAM_ROOT="/nonexistent")
        out = subprocess.run([sys.executable, "-B", "-c", "import backup; print(sorted(k for k in backup.ENV "
                              "if k.startswith('GIT_') or k == 'ISLAM_ROOT'))"],
                             cwd=ROOT / "scripts", env=env, capture_output=True, text=True, check=True).stdout
        self.assertEqual(out.strip(), "['GIT_NO_REPLACE_OBJECTS']")


if __name__ == "__main__":
    unittest.main()
