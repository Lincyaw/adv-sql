from __future__ import annotations

from pathlib import Path
import subprocess
import sys
import unittest


ROOT = Path(__file__).resolve().parent.parent


class SlowQueryDemoCliTests(unittest.TestCase):
    def test_run_help_exits_successfully(self) -> None:
        proc = subprocess.run(
            [sys.executable, "scripts/slow_query_demo_run.py", "--help"],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
        )

        self.assertEqual(0, proc.returncode)
        self.assertIn("Run the slow-query demo case", proc.stdout)

    def test_verify_help_exits_successfully(self) -> None:
        proc = subprocess.run(
            [sys.executable, "scripts/slow_query_demo_verify.py", "--help"],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
        )

        self.assertEqual(0, proc.returncode)
        self.assertIn("Verify a slow-query demo case", proc.stdout)

    def test_loop_help_exits_successfully(self) -> None:
        proc = subprocess.run(
            [sys.executable, "scripts/slow_query_demo_loop.py", "--help"],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
        )

        self.assertEqual(0, proc.returncode)
        self.assertIn("autoresearch-style loop", proc.stdout)

    def test_judge_help_exits_successfully(self) -> None:
        proc = subprocess.run(
            [sys.executable, "scripts/slow_query_demo_judge.py", "--help"],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
        )

        self.assertEqual(0, proc.returncode)
        self.assertIn("Judge diagnosis relevance", proc.stdout)

    def test_campaign_views_help_exits_successfully(self) -> None:
        proc = subprocess.run(
            [sys.executable, "scripts/slow_query_demo_campaign_views.py", "--help"],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
        )

        self.assertEqual(0, proc.returncode)
        self.assertIn("research-agent filesystem view", proc.stdout)


if __name__ == "__main__":
    unittest.main()
