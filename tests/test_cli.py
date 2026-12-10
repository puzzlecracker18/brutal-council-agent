"""End-to-end CLI tests verifying formatting outputs, doctor/directors commands, and gate exit codes."""

from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from brutal_council.cli import main


class CliTests(unittest.TestCase):
    def test_directors_and_doctor_commands(self) -> None:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(main(["directors"]), 0)
            self.assertEqual(main(["doctor"]), 0)
        out = buf.getvalue()
        self.assertIn("Hook & Attention", out)
        self.assertIn("offline", out)

    def test_gate_exit_code_kill_on_hazardous_code(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad_py = Path(tmp) / "bad_worker.py"
            bad_py.write_text(
                "api_key = 'sk_hardcoded_secret_token_9999'\n"
                "def run(q):\n"
                "    eval(q)\n"
                "    try:\n"
                "        execute(f'SELECT * FROM users WHERE id={q}')\n"
                "    except:\n"
                "        pass\n",
                encoding="utf-8",
            )
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = main(["audit", str(bad_py), "--provider", "offline", "--format", "json", "--gate"])
            self.assertEqual(rc, 2)
            payload = json.loads(buf.getvalue())
            self.assertEqual(payload["verdict"], "KILL")
            self.assertIsNotNone(payload["rebuilt_candidate"])

    def test_filter_markdown_output(self) -> None:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = main(
                [
                    "filter",
                    "Thrilled and humbled Flowify seamless",
                    "Cut churn 38% with zero external keys",
                    "--provider",
                    "offline",
                    "--format",
                    "markdown",
                ]
            )
        self.assertEqual(rc, 0)
        md = buf.getvalue()
        self.assertIn("## Brutal Council Verdict:", md)
        self.assertIn("### Candidate Leaderboard", md)
        self.assertIn("### 10-Director Scorecard", md)


if __name__ == "__main__":
    unittest.main()
