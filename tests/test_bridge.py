import json, os, stat, subprocess, sys, tempfile, time, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import bridge

class BridgeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name) / "bridge"
        stub = ROOT / "tests" / "stub-ego-browser.py"
        stub.chmod(0o755)
        os.environ["EGO_BRIDGE_EGO_BROWSER"] = str(stub)
        os.environ["EGO_BRIDGE_TIMEOUT"] = "2"
        os.environ["EGO_BRIDGE_MAX_OUTPUT_BYTES"] = "100000"
        os.environ.pop("EGO_BRIDGE_POLICY", None)
        self.cfg = bridge.Config(str(self.home))
        bridge.ensure_dirs(self.cfg)
    def tearDown(self):
        self.tmp.cleanup()
    def drop(self, name, body):
        tmp = self.cfg.inbox / f".tmp-{name}.js"
        tmp.write_text(body)
        os.rename(tmp, self.cfg.inbox / f"{name}.js")
    def receipt(self, name):
        return json.loads((self.cfg.outbox / f"{name}.receipt.json").read_text())

    def test_smoke_and_receipt(self):
        self.drop("smoke", "console.log('hi')")
        [rec] = bridge.process_once(self.cfg)
        self.assertEqual(rec["status"], "ok")
        self.assertEqual(rec["exit_code"], 0)
        self.assertTrue(rec["untrusted_output"])
        self.assertIn("stub ok", (self.cfg.outbox / "smoke.stdout.txt").read_text())
        self.assertTrue((self.cfg.done / "smoke.js").exists())
        self.assertEqual(stat.S_IMODE(self.cfg.inbox.stat().st_mode), 0o700)

    def test_failure_exit_code(self):
        self.drop("bad", "// STUB:fail")
        [rec] = bridge.process_once(self.cfg)
        self.assertEqual((rec["status"], rec["exit_code"]), ("failed", 3))

    def test_timeout_kills_process_group(self):
        self.drop("slow", "// STUB:sleep")
        t0 = time.time()
        [rec] = bridge.process_once(self.cfg)
        self.assertEqual(rec["status"], "timeout")
        self.assertTrue(rec["timed_out"])
        self.assertLess(time.time() - t0, 12)

    def test_output_cap_and_redaction(self):
        self.drop("huge", "// STUB:huge")
        self.drop("secret", "// STUB:secret")
        bridge.process_once(self.cfg)
        out = (self.cfg.outbox / "huge.stdout.txt").read_bytes()
        self.assertLess(len(out), 101000)
        self.assertTrue(self.receipt("huge")["stdout_truncated"])
        secret = (self.cfg.outbox / "secret.stdout.txt").read_text()
        self.assertNotIn("abcdefgh12345678", secret)
        self.assertIn("[REDACTED]", secret)

    def test_symlink_and_bad_name_rejected(self):
        target = Path(self.tmp.name) / "evil.js"; target.write_text("x")
        os.symlink(target, self.cfg.inbox / "link.js")
        (self.cfg.inbox / "bad name.js").write_text("x")
        recs = bridge.process_once(self.cfg)
        self.assertEqual(sorted(r["status"] for r in recs), ["rejected", "rejected"])

    def test_oversized_task_rejected(self):
        os.environ["EGO_BRIDGE_MAX_TASK_BYTES"] = "10"
        cfg = bridge.Config(str(self.home)); bridge.ensure_dirs(cfg)
        self.drop("big", "x" * 50)
        [rec] = bridge.process_once(cfg)
        self.assertEqual(rec["status"], "rejected")
        os.environ.pop("EGO_BRIDGE_MAX_TASK_BYTES")

    def test_block_dangerous_policy(self):
        os.environ["EGO_BRIDGE_POLICY"] = "block-dangerous"
        cfg = bridge.Config(str(self.home)); bridge.ensure_dirs(cfg)
        self.drop("danger", "const cp=require('child_process')")
        [rec] = bridge.process_once(cfg)
        self.assertEqual(rec["status"], "blocked")
        self.assertIn("child_process", rec["risk_signals"])
        os.environ.pop("EGO_BRIDGE_POLICY")

    def test_pause_and_cleanup(self):
        self.drop("queued", "console.log(1)")
        bridge.write_private(self.cfg.pause_file, b"paused\n")
        self.assertEqual(bridge.process_once(self.cfg), [])
        self.cfg.pause_file.unlink()
        old = self.cfg.done / "old.js"; old.write_text("x")
        past = time.time() - 30 * 86400
        os.utime(old, (past, past))
        self.assertGreaterEqual(bridge.cleanup(self.cfg), 1)
        self.assertFalse(old.exists())

    def test_wide_permissions_refused(self):
        os.chmod(self.cfg.inbox, 0o777)
        with self.assertRaises(SystemExit):
            bridge.process_once(self.cfg)
        os.chmod(self.cfg.inbox, 0o700)

    def test_ego_browser_permission_policy(self):
        stub = ROOT / "tests" / "stub-ego-browser.py"
        stub.chmod(0o775)  # group-writable like macOS app bundle helpers
        path, err = bridge.resolve_ego_browser(self.cfg)
        self.assertIsNone(err)
        stub.chmod(0o777)
        path, err = bridge.resolve_ego_browser(self.cfg)
        self.assertIsNotNone(err)
        stub.chmod(0o755)

    def test_doctor_cli(self):
        env = dict(os.environ, EGO_BRIDGE_HOME=str(self.home))
        r = subprocess.run([sys.executable, str(ROOT / "src" / "bridge.py"), "doctor"],
                           capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('"ego_browser"', r.stdout)

if __name__ == "__main__":
    unittest.main(verbosity=2)
