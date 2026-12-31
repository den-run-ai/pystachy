# Documented deviation: where the local time zone is not UTC, datetime.strptime()'s %Z of that
# zone's names raises NotImplementedError: Pystachy has no time.tzname, from which CPython reads
# them (after time.tzset()). UTC and GMT parse, and other names do not match, as in CPython.
# CPython prints a datetime for EST and for EDT
import os

os.environ["TZ"] = "EST5EDT"
import _strptime
from datetime import datetime

for s in ["2024-01-02 UTC", "2024-01-02 EST", "2024-07-02 EDT", "2024-01-02 PST"]:
    try:
        print(repr(_strptime._strptime_datetime(datetime, s, "%Y-%m-%d %Z")))
    except ValueError as e:
        print("ValueError:", e)
    except NotImplementedError as e:
        print("NotImplementedError:", e)
