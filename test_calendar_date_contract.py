import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = str(Path(__file__).with_name("calendar_date_contract.py"))
GOOD = "DTSTART;VALUE=DATE:20261219\r\nDTEND;VALUE=DATE:20261220"
TIMED = "DTSTART:20261219T000000Z\r\nDTEND:20261220T000000Z"


class CalendarTest(unittest.TestCase):
    def run_calendar(self, content, uid="sample"):
        with tempfile.TemporaryDirectory() as directory:
            artifact = Path(directory) / "calendar.ics"
            artifact.write_bytes(("BEGIN:VCALENDAR\r\nVERSION:2.0\r\n" + content +
                                  "\r\nEND:VCALENDAR\r\n").encode())
            return subprocess.run([sys.executable, SCRIPT, str(artifact), "--uid", uid,
                                   "--start", "2026-12-19", "--end-exclusive", "2026-12-20"],
                                  text=True, capture_output=True)

    @staticmethod
    def event(fields, uid="sample"):
        return f"BEGIN:VEVENT\r\nUID:{uid}\r\n{fields}\r\nEND:VEVENT"

    def test_mixed_timed_and_date(self):
        self.assertEqual(self.run_calendar(self.event(TIMED, "timed") + "\r\n" +
                                           self.event(GOOD)).returncode, 0)

    def test_utc_midnight_is_not_date(self):
        result = self.run_calendar(self.event(TIMED))
        self.assertEqual(result.returncode, 1)
        self.assertEqual(len(json.loads(result.stdout)["errors"]), 2)

    def test_inclusive_end_is_rejected(self):
        result = self.run_calendar(self.event(GOOD.replace("20261220", "20261219")))
        self.assertIn("DTEND:expected-2026-12-20-got-2026-12-19", result.stdout)

    def test_quoted_folded_and_case_insensitive(self):
        fields = GOOD.lower().replace("value=date", 'value="date"').replace("20261219", "2026\r\n 1219")
        self.assertEqual(self.run_calendar(self.event(fields)).returncode, 0)

    def test_date_with_timezone_is_rejected(self):
        result = self.run_calendar(self.event(GOOD.replace("DTSTART;", "DTSTART;TZID=Etc/UTC;")))
        self.assertIn("DTSTART:expected-date-without-timezone", result.stdout)

    def test_alarm_content_is_not_event_content(self):
        calendar = self.event(GOOD + "\r\nBEGIN:VALARM\r\n" + TIMED + "\r\nEND:VALARM")
        self.assertEqual(self.run_calendar(calendar).returncode, 0)

    def test_multiple_matches_are_rejected(self):
        result = self.run_calendar(self.event(GOOD) + "\r\n" + self.event(GOOD))
        self.assertEqual(result.returncode, 1)
        self.assertIn("expected-one-event-with-uid", result.stdout)

    def test_bad_structure_is_input_error(self):
        self.assertEqual(self.run_calendar("BEGIN:VEVENT").returncode, 2)


if __name__ == "__main__":
    unittest.main()
