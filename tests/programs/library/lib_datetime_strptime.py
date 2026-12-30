# datetime.strptime() through lib/_strptime.py, a port of CPython's for the C locale: each common
# directive, the C locale's %c, %x, %X and %r, %z's forms, %Z's UTC and GMT, the ISO and week
# directives, defaults, whitespace and case, and CPython's ValueError messages
from datetime import datetime

cases = [
    ("2024-01-02 03:04:05", "%Y-%m-%d %H:%M:%S"),
    ("2024-01-02T03:04:05.123", "%Y-%m-%dT%H:%M:%S.%f"),
    ("2024-01-02 03:04:05.000001", "%Y-%m-%d %H:%M:%S.%f"),
    ("2024-01-02 03:04:05+0530", "%Y-%m-%d %H:%M:%S%z"),
    ("2024-01-02 03:04:05-07:00", "%Y-%m-%d %H:%M:%S%z"),
    ("2024-01-02 03:04:05+01:02:03.5", "%Y-%m-%d %H:%M:%S%z"),
    ("2024-01-02 03:04:05Z", "%Y-%m-%d %H:%M:%S%z"),
    ("2024-01-02 03:04:05 UTC", "%Y-%m-%d %H:%M:%S %Z"),
    ("2024-01-02 gmt", "%Y-%m-%d %Z"),
    ("2024-01-02 +0100 UTC", "%Y-%m-%d %z %Z"),
    ("Tue Jan  2 03:04:05 2024", "%a %b %d %H:%M:%S %Y"),
    ("Tuesday, January 02, 2024", "%A, %B %d, %Y"),
    ("02/01/24 11:30 PM", "%d/%m/%y %I:%M %p"),
    ("12:00 am 2024 001", "%I:%M %p %Y %j"),
    ("12:15 PM 2024 001", "%I:%M %p %Y %j"),
    ("2024 060", "%Y %j"),
    ("24-366", "%y-%j"),
    ("68 1 1", "%y %m %d"),
    ("69 1 1", "%y %m %d"),
    ("2024 W05 1", "%Y W%W %w"),
    ("2024 05 3", "%Y %U %u"),
    ("2024 00 0", "%Y %U %w"),
    ("2024-W05-2", "%G-W%V-%u"),
    ("2021-W01-1", "%G-W%V-%u"),
    ("2024 10%", "%Y %d%%"),
    ("2024-1-2", "%Y-%m-%d"),
    ("  2024-01-02", "%Y-%m-%d"),
    ("2024-01-02", "%Y-%m-%d   "),
    ("2024  01\t02", "%Y %m %d"),
    ("JAN 5 2024", "%b %d %Y"),
    ("sEpTeMbEr 2024", "%B %Y"),
    ("10:30:45", "%H:%M:%S"),
    ("2024", "%Y"),
    ("2024 13:30", "%Y %T"),
    ("2024 13:30", "%Y %R"),
    ("Tue Jan  2 03:04:05 2024", "%c"),
    ("tue jan 02 23:04:05 2024", "%c"),
    ("01/02/24", "%x"),
    ("1/2/99", "%x"),
    ("03:04:05", "%X"),
    ("03:04:05 PM", "%r"),
    ("13:04:05 PM", "%r"),
    ("2024-01-02 03:04:05", "%x"),
    ("2024-13-01", "%Y-%m-%d"),
    ("2024-01-02 extra", "%Y-%m-%d"),
    ("2024-01-02", "%Y-%m-%d %H"),
    ("2024-02-30", "%Y-%m-%d"),
    ("2023-02-29", "%Y-%m-%d"),
    ("2024", "%Y %Q"),
    ("2024 %", "%Y %"),
    ("2024 %", "%Y %%%"),
    ("2024-01-02 03:04:05+05:3", "%Y-%m-%d %H:%M:%S%z"),
    ("2024-01-02 03:04:05+05:30:1", "%Y-%m-%d %H:%M:%S%z"),
    ("2024-01-02 EST", "%Y-%m-%d %Z"),
    ("2024 05 1", "%Y %V %u"),
    ("2024 001 W01 1", "%G %j W%V %u"),
    ("2024 W01", "%G W%V"),
    ("2024 1", "%G %u"),
    ("2024 W01 1", "%Y W%V %u"),
    ("2024 W01 1", "%G W%U %u"),
    ("24 1 1 2024", "%y %m %d %Y"),
    (" ", "%Y"),
]
for s, f in cases:
    try:
        print(repr(datetime.strptime(s, f)))
    except ValueError as e:
        print("ValueError:", e)

d = datetime.strptime("2024-06-30 23:59:58.5 -0330", "%Y-%m-%d %H:%M:%S.%f %z")
print(d.isoformat(), d.utcoffset(), d.tzname(), d.microsecond)
print(datetime.strptime("1999", "%Y").date(), datetime.strptime("1900", "%Y").weekday())
