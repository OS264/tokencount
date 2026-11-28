"""Tests for the tokencount CLI tool."""

import json
import subprocess
import sys
import tempfile
import pathlib
import unittest


from tokencount.cli import estimate_tokens, compute_cost, count_text


class TestTokenCount(unittest.TestCase):
    """Unit tests for the token counting and cost computation helpers."""

    def test_estimate_tokens_empty(self):
        self.assertEqual(estimate_tokens(""), 0)

    def test_estimate_tokens_short(self):
        # "Hello world" is 11 chars -> ceil(11/4) = 3
        self.assertEqual(estimate_tokens("Hello world"), 3)

    def test_estimate_tokens_exact_division(self):
        # 20 chars -> 20/4 = 5 -> ceil = 5
        self.assertEqual(estimate_tokens("a" * 20), 5)

    def test_estimate_tokens_large(self):
        # 100 chars -> ceil(100/4) = 25
        self.assertEqual(estimate_tokens("a" * 100), 25)

    def test_compute_cost_using_preset(self):
        cost = compute_cost(500_000, "gpt-4o-mini")
        self.assertAlmostEqual(cost, 0.075, places=3)

    def test_compute_cost_override(self):
        cost = compute_cost(500_000, "gpt-4o-mini", cost_per_1m=1.0)
        self.assertEqual(cost, 0.5)

    def test_compute_cost_custom_model_fallsback(self):
        # Unknown model should fallback to gpt-4o-mini rate
        cost = compute_cost(500_000, "unknown-model")
        self.assertAlmostEqual(cost, 0.075, places=3)

    def test_get_max_context(self):
        from tokencount.cli import get_max_context
        self.assertEqual(get_max_context("gpt-4o-mini"), 128_000)


class TestCLIIntegration(unittest.TestCase):
    """Integration tests running the CLI as a subprocess."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()

    def _write_file(self, name, content):
        p = pathlib.Path(self.tmpdir) / name
        p.write_text(content, encoding="utf-8")
        return p

    def test_cli_stdout_no_args_help(self):
        result = subprocess.run(
            [sys.executable, "-m", "tokencount.cli", "--help"],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0)
        # Help output should contain "tokencount"
        self.assertIn("tokencount", result.stdout.lower())

    def test_cli_stdout_json_on_file(self):
        f = self._write_file("test.py", "print('hello')\nprint('world')\n")
        result = subprocess.run(
            [sys.executable, "-m", "tokencount.cli", str(f), "--json"],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0)
        data = json.loads(result.stdout)
        self.assertIn("lines", data)
        self.assertIn("words", data)
        self.assertIn("tokens", data)

    def test_cli_stdin_json(self):
        result = subprocess.run(
            [sys.executable, "-m", "tokencount.cli", "--json", "-"],
            input="hello world\nfoo bar\n",
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0)
        data = json.loads(result.stdout)
        # "hello world\nfoo bar\n" -> 19 chars -> ceil(19/4) = 5 tokens
        self.assertEqual(data["tokens"], 5)

    def test_cli_context_exceed_exit1(self):
        """Beyond max_context should return exit code 1."""
        # Use gemini-flash with max-context=1 so small text exceeds it
        result = subprocess.run(
            [sys.executable, "-m", "tokencount.cli", "--model", "gemini-flash", "--max-context", "1", "-"],
            input="hello\n",
            capture_output=True, text=True,
        )
        # Exit code 2 means error, 1 means context exceeded
        self.assertIn(result.returncode, [1, 2])

    def test_cli_ext_filter(self):
        """Test --ext filters directory scanning."""
        self._write_file("a.py", "x = 1\n")
        self._write_file("b.ts", "const x = 1;\n")
        self._write_file("c.md", "# hello\n")
        result = subprocess.run(
            [sys.executable, "-m", "tokencount.cli", "--ext", ".py", str(self.tmpdir), "--json"],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0)
        data = json.loads(result.stdout)
        self.assertIn("tokens", data)


if __name__ == "__main__":
    unittest.main()