"""Pure snapshot comparisons. No network or API substitutes required."""

import unittest
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from agent.hope_monitor import DETROIT, HOPE_URL, _read, _record

TEXT = "HOPE application deadline under review\n| 1 | $12,345 |\n"


class MonitorTests(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.folder = Path(work.name)
        self.now = datetime(2026, 12, 12, 14, tzinfo=DETROIT)

    def record(self, text=TEXT, url=HOPE_URL):
        self.now += timedelta(days=1)
        return _record({"url": url, "raw_content": text}, self.now, self.folder)

    def test_first_and_unchanged(self):
        first = self.record()
        self.assertEqual(first["status"], "baseline")
        self.assertIn(HOPE_URL, (self.folder / "monitor.md").read_text())
        second = self.record()
        self.assertEqual(second["status"], "unchanged")
        self.assertEqual(second["previous_at"], first["checked_at"])
        self.assertEqual(second["changes"], {})
        self.assertEqual(len(_read(self.folder)["pages"][0]["sha256"]), 64)

    def test_ignore_unrelated_edits(self):
        self.record()
        update = self.record(TEXT + "Different menu item")
        self.assertEqual(update["status"], "page")
        self.assertEqual(update["changes"], {})

    def test_notice_and_income_changes(self):
        self.record()
        update = self.record("2027 HOPE dates not confirmed\n| 1 | $12,346 |\n")
        self.assertEqual(update["status"], "changed")
        changed = update["changes"]
        self.assertEqual(changed["dates"]["current"], ["2027 HOPE dates not confirmed"])
        self.assertEqual(changed["income"]["previous"], ["| 1 | $12,345 |"])
        self.assertEqual(changed["income"]["current"], ["| 1 | $12,346 |"])

    def test_failed_check_preserves_previous(self):
        self.record()
        previous = _read(self.folder)
        for text, url in [
            ("", HOPE_URL),
            ("HOPE", HOPE_URL),
            (TEXT, "https://example.org"),
        ]:
            with self.assertRaises(ValueError):
                self.record(text, url)
            self.assertEqual(_read(self.folder), previous)
