"""Check that one iCalendar event exports the intended all-day date range."""
from collections import defaultdict
from datetime import date
import argparse
import json
from pathlib import Path
import re
import sys


def events(raw):
    unfolded = re.sub(rb"\r?\n[ \t]", b"", raw)
    stack, current = [], None
    result = []
    for line in unfolded.decode("utf-8-sig").splitlines():
        if not line:
            continue
        key, colon, text = line.partition(":")
        if not colon:
            raise ValueError("malformed content line")
        name, _, params = key.partition(";")
        name = name.upper()
        if name == "BEGIN":
            kind = text.upper()
            if stack == ["VCALENDAR"] and kind == "VEVENT":
                current = defaultdict(list)
            stack.append(kind)
        elif name == "END":
            if not stack or stack[-1] != text.upper():
                raise ValueError("mismatched component close")
            if stack == ["VCALENDAR", "VEVENT"]:
                result.append(current)
                current = None
            stack.pop()
        elif stack == ["VCALENDAR", "VEVENT"] and name in ("UID", "DTSTART", "DTEND", "DURATION"):
            current[name].append((params, text))
    if stack:
        raise ValueError("unclosed calendar component")
    return result


def as_date(params, value):
    tokens = params.upper().split(";")
    if tokens.count("VALUE=DATE") + tokens.count('VALUE="DATE"') != 1 or any(
        token.startswith("TZID=") for token in tokens
    ) or sum(token.startswith("VALUE=") for token in tokens) != 1:
        return None
    if not re.fullmatch(r"[0-9]{8}", value):
        return None
    try:
        return date(int(value[:4]), int(value[4:6]), int(value[6:8]))
    except ValueError:
        return None


def check(raw, uid, start, end):
    matches = [event for event in events(raw) if any(v == uid for _, v in event["UID"])]
    if len(matches) != 1 or len(matches[0]["UID"]) != 1:
        return ["expected-one-event-with-uid"]
    event = matches[0]
    errors = []
    for name, expected in (("DTSTART", start), ("DTEND", end)):
        fields = event[name]
        if len(fields) != 1:
            errors.append(f"{name}:expected-one-property")
        elif (actual := as_date(*fields[0])) is None:
            errors.append(f"{name}:expected-date-without-timezone")
        elif actual != expected:
            errors.append(f"{name}:expected-{expected.isoformat()}-got-{actual.isoformat()}")
    if event["DURATION"]:
        errors.append("DURATION:not-allowed-with-explicit-DTEND")
    return errors


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--uid", required=True, help="UID as written in the export")
    parser.add_argument("--start", required=True, type=date.fromisoformat)
    parser.add_argument("--end-exclusive", required=True, type=date.fromisoformat)
    args = parser.parse_args(argv)
    if args.end_exclusive <= args.start:
        parser.error("exclusive end must be later than the start")
    try:
        with args.file.open("rb") as source:
            raw = source.read(16 * 1024 * 1024 + 1)
        if len(raw) > 16 * 1024 * 1024:
            raise ValueError("file exceeds 16 MiB")
        errors = check(raw, args.uid, args.start, args.end_exclusive)
    except (OSError, ValueError) as error:
        print(f"unable to check calendar: {error}", file=sys.stderr)
        return 2
    print(json.dumps({"ok": not errors, "uid": args.uid, "errors": errors}))
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
