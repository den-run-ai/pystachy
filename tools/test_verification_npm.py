"""Exercise the release workflow's two submission paths without reaching a registry."""

import base64
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
RELEASE = yaml.load((ROOT / ".github/workflows/release.yml").read_text(), Loader=yaml.BaseLoader)
JOBS = RELEASE["jobs"]
SUBMIT = JOBS["npm-publish"]


class NpmReleaseTests(unittest.TestCase):
    def test_stage_uses_the_verification_gate_and_waits_for_approval(self):
        modes = RELEASE["on"]["workflow_dispatch"]["inputs"]["npm"]
        self.assertEqual(modes["default"], "off")
        self.assertEqual(modes["options"], ["off", "verify", "stage", "publish"])
        self.assertIn("inputs.npm == 'stage'", JOBS["npm-build"]["if"])
        self.assertIn("inputs.npm != 'stage'", JOBS["prepare"]["if"])
        self.assertEqual(SUBMIT["needs"], "npm-build")
        self.assertEqual(SUBMIT["if"], "inputs.npm == 'stage' || inputs.npm == 'publish'")
        self.assertEqual(SUBMIT["environment"]["name"], "npm")
        steps = SUBMIT["steps"]
        self.assertEqual(steps[-1]["if"], "inputs.npm == 'publish'")
        self.assertIn("dist.integrity", steps[-1]["run"])
        self.assertEqual(steps[-2]["env"]["NPM_MODE"], "${{ inputs.npm }}")
        self.assertEqual(steps[-3]["if"], "inputs.npm == 'stage'")
        self.assertIn("npm@11.21.3", steps[-3]["run"])
        self.assertEqual(steps[-4]["run"], "sha256sum --check SHA256SUMS")

    def test_submit_only_the_requested_command_and_clean_up_on_failure(self):
        script = SUBMIT["steps"][-2]["run"]
        for mode, token, status in (("stage", "test", 0), ("publish", "test", 0),
                                    ("stage", "test", 23), ("stage", "", 1), ("other", "test", 1)):
            with self.subTest(mode=mode, status=status), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                (root / "dist").mkdir()
                (root / "dist/package.tgz").write_bytes(b"tested")
                npm = root / "npm"
                npm.write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> calls\nexit "$STATUS"\n')
                npm.chmod(0o755)
                summary = root / "summary"
                env = dict(PATH=tmp + os.pathsep + os.defpath, RUNNER_TEMP=tmp, NPM_MODE=mode, NPM_TOKEN=token,
                           STATUS=str(status), DIST_TAG="alpha", PACKAGE_VERSION="1.2.3-alpha.1",
                           GITHUB_STEP_SUMMARY=str(summary))
                run = subprocess.run(["bash", "-e", "-o", "pipefail", "-c", script],
                                     env=env, cwd=root, capture_output=True, text=True, timeout=10)
                self.assertEqual(run.returncode, status, run.stderr)
                self.assertFalse(list(root.glob("publish.*")))
                if status == 1:
                    self.assertFalse((root / "calls").exists())
                else:
                    calls = (root / "calls").read_text().splitlines()
                    self.assertEqual(len(calls), 1)
                    action = "stage publish" if mode == "stage" else "publish"
                    self.assertTrue(calls[0].startswith(f"{action} ./dist/package.tgz --userconfig "))
                    self.assertTrue(calls[0].endswith(" --provenance --access public --tag alpha"))
                if mode == "stage" and status == 0:
                    digest = base64.b64encode(hashlib.sha512(b"tested").digest()).decode()
                    self.assertIn("sha512-" + digest, summary.read_text())
                    self.assertIn("approve", summary.read_text())
                else:
                    self.assertFalse(summary.exists())

    def test_wait_for_the_registry_to_serve_the_published_tarball(self):
        script = SUBMIT["steps"][-1]["run"]
        want = "sha512-" + base64.b64encode(hashlib.sha512(b"tested").digest()).decode()
        # (answers: the hash that npm view prints at each call, "-" for a version not served yet)
        for answers, status, sleeps in (([want], 0, 0), (["-", "-", "-", want], 0, 3),
                                        (["-", "sha512-other", want], 1, 1), (["-"] * 50, 1, 40)):
            with self.subTest(answers=answers[:4]), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                (root / "dist").mkdir()
                (root / "dist/package.tgz").write_bytes(b"tested")
                (root / "answers").write_text("".join(a + "\n" for a in answers))
                npm = root / "npm"
                npm.write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> calls\nn=$(wc -l < calls)\n'
                               'a=$(sed -n "${n}p" answers)\n[ "$a" = - ] && exit 1\nprintf "%s\\n" "$a"\n')
                npm.chmod(0o755)
                sleep = root / "sleep"
                sleep.write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> slept\n')
                sleep.chmod(0o755)
                env = dict(PATH=tmp + os.pathsep + os.defpath, PACKAGE_VERSION="1.2.3")
                run = subprocess.run(["bash", "-e", "-o", "pipefail", "-c", script],
                                     env=env, cwd=root, capture_output=True, text=True, timeout=30)
                self.assertEqual(run.returncode, status, run.stderr)
                slept = (root / "slept").read_text().splitlines() if (root / "slept").exists() else []
                self.assertEqual(slept, ["15"] * sleeps)
                calls = (root / "calls").read_text().splitlines()
                self.assertEqual(set(calls), {"view pystachy@1.2.3 dist.integrity"})
                if status:
                    served = "nothing" if answers[-1] == "-" else "sha512-other"
                    self.assertIn(f"the registry serves {served}, not {want}", run.stderr)
