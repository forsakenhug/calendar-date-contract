# Calendar Date Contract

Check an exported iCalendar file for a specific **all-day** event. A UTC
midnight event is still a timed event; its displayed date can differ across
time zones. The check compares the actual wire format with the two calendar
dates your test expects.

```sh
python calendar_date_contract.py exported.ics \
  --uid sample@example.test --start 2026-12-19 --end-exclusive 2026-12-20
```

This expects the selected event to contain:
```ics
DTSTART;VALUE=DATE:20261219
DTEND;VALUE=DATE:20261220
```

A one-day event ends at the next date. This explicit-end contract is narrower
than [RFC 5545 §3.6.1](https://datatracker.ietf.org/doc/html/rfc5545#section-3.6.1):
valid iCalendar events may omit DTEND or use DURATION, but this check expects
an explicit DTEND. It intentionally rejects ambiguous matches, including
multiple instances sharing one UID. It is not a full iCalendar validator,
a recurrence engine, or an importer test for a particular calendar app.

The exit status is 0 for a match, 1 for a contract mismatch and 2 for an
input/configuration error. The command never edits the file. No dependencies
beyond Python 3.9+. Use `python -m unittest -v` for the fixture tests.

## Reproduced case

The [calendar exporter](https://github.com/Amal-Abushiesha/multimodal-input-to-ics/blob/5e7a1f4d616988fce70dac423fc15f76a28a2d45/calendar_io.py)
at `5e7a1f4` serialized a synthetic midnight-to-midnight interval as two UTC
date-time properties. This check rejected both properties for an explicitly
all-day test case. A DATE-valued variant with the same UID passed. This
exercised the actual Python exporter on local synthetic input, not AI
extraction or calendar-client rendering.
