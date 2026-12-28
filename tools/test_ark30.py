"""Offline unit checks for the onboarding tool. The native demo runs separately in CI."""

import copy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import ark30


class Onboarding(unittest.TestCase):
    def test_install_plans_match_the_soaked_pin(self):
        from soak.run import PIN
        self.assertEqual(ark30.PIN, PIN)
        for label in ("macos-arm64", "linux-arm64", "linux-x86_64"):
            self.assertEqual(ark30.plan(label), [
                "blood", "pkg", "add", f"github:hashgraph-online/ark-30-blood@{PIN}",
                "--path", f"packages/{label}", "--name", "ark30", "--allow-ffi",
            ])

    def test_unknown_abi_fails_closed(self):
        with patch("platform.system", return_value="Linux"), patch("platform.machine", return_value="x86_64"):
            with patch("platform.libc_ver", return_value=("musl", "1.2")):
                with self.assertRaises(ark30.Problem):
                    ark30.host()

    def test_pinned_direct_dependency_required(self):
        info = dict(ok=True, name="ark30", version="0.4.0", test_only=False, allow_ffi=True,
                    caps=[], cached=True, cache_path="cache",
                    source=dict(kind="git", path="packages/linux-arm64", rev=ark30.PIN,
                                commit=ark30.PIN, url=f"https://github.com/{ark30.REPO}.git"))
        ark30.check_dependency(info, "linux-arm64")
        for key, bad in [("test_only", True), ("caps", ["Net"]), ("allow_ffi", False),
                         ("version", "0.3.0"), ("cached", False), ("source.rev", "main"),
                         ("source.commit", "f" * 40), ("source.path", "packages/linux-x86_64"),
                         ("source.url", "https://example.invalid/other")]:
            with self.subTest(key=key):
                changed = copy.deepcopy(info)
                if key.startswith("source."):
                    changed["source"][key.split(".")[1]] = bad
                else:
                    changed[key] = bad
                with self.assertRaises(ark30.Problem):
                    ark30.check_dependency(changed, "linux-arm64")

    def test_existing_skill_conflict_prevents_partial_copy(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill = root / ark30.SKILL / "SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.write_text("local work")
            with self.assertRaises(ark30.Problem):
                ark30.attach(root, True)
            self.assertEqual(skill.read_text(), "local work")
            self.assertFalse((root / ark30.ADAPTER).exists())

    def test_adapter_refuses_symlink_parent(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "other").mkdir()
            (root / ark30.ADAPTER.parent).symlink_to(root / "other", target_is_directory=True)
            with self.assertRaises(ark30.Problem):
                ark30.attach(root, False)
            self.assertEqual(list((root / "other").iterdir()), [])

    def test_repeated_attach_preserves_user_files(self):
        with TemporaryDirectory() as tmp, patch.object(ark30, "blood"):
            root = Path(tmp)
            self.assertEqual(ark30.attach(root, False)["added"], [str(ark30.ADAPTER)])
            self.assertFalse((root / ark30.SKILL).exists())
            self.assertEqual(len(ark30.attach(root, True)["added"]), 2)
            self.assertEqual(ark30.attach(root, True)["added"], [])
            path = root / ark30.ADAPTER
            path.write_text("user changes")
            with self.assertRaises(ark30.Problem):
                ark30.attach(root, True)
            self.assertEqual(path.read_text(), "user changes")

    def test_failed_compile_removes_only_new_files(self):
        with TemporaryDirectory() as tmp, patch.object(ark30, "blood", side_effect=ark30.Problem("bad", "bad")):
            root = Path(tmp)
            unrelated = root / "existing.blood"
            unrelated.write_text("local work")
            with self.assertRaises(ark30.Problem):
                ark30.attach(root, True)
            self.assertEqual([f for f in root.rglob("*") if f.is_file()], [unrelated])

    def test_demo_rejects_nonempty_destination(self):
        with TemporaryDirectory() as tmp, patch.object(ark30, "toolchain"), patch.object(ark30, "verified"):
            root = Path(tmp)
            marker = root / "existing"
            marker.write_text("untouched")
            with self.assertRaises(ark30.Problem):
                ark30.demo(root, "macos-arm64")
            self.assertEqual(marker.read_text(), "untouched")

    def test_json_failure_reports_no_source_text(self):
        with patch.object(ark30.subprocess, "run", return_value=ark30.subprocess.CompletedProcess(
                [], 1, "synthetic proof", "synthetic signature")):
            with self.assertRaises(ark30.Problem) as exc:
                ark30.blood(Path("."), "check", "--frozen")
            self.assertNotIn("synthetic", str(exc.exception))

    def test_model_schema_disallows_effects(self):
        schema = json.loads((ark30.SOURCE / "status.schema.json").read_bytes())
        self.assertFalse(schema["additionalProperties"])
        self.assertEqual(set(schema["required"]), {"status", "canExecute", "committed", "delivery"})
        for field in ("canExecute", "committed"):
            self.assertIs(schema["properties"][field]["const"], False)
        self.assertEqual(schema["properties"]["delivery"]["const"], "unknown")


if __name__ == "__main__":
    unittest.main()
