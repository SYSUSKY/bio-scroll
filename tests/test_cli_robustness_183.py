"""1.8.3 CLI robustness: closed pipes do not traceback."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "bio_scroll"))

import bio_scroll.cli as cli_module
from bio_scroll.release import update as update_module


class CliRobustness183Tests(unittest.TestCase):
    def test_closed_pipe_in_project_cli_exits_cleanly(self) -> None:
        with mock.patch.object(cli_module, "run", side_effect=BrokenPipeError):
            self.assertEqual(cli_module.main([]), 0)

    def test_closed_pipe_in_update_cli_exits_cleanly(self) -> None:
        with mock.patch.object(update_module, "remote_latest_tag", side_effect=BrokenPipeError):
            self.assertEqual(update_module.main(["--check"]), 0)


if __name__ == "__main__":
    unittest.main()
