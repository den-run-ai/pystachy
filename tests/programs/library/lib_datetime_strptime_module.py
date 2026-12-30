# datetime.strptime() through the module's name, in a function, and the DeprecationWarning of a
# day of month without a year, which catch_warnings() records (Pystachy's location is <sys>:0)
import datetime
import warnings


def parse(s: str, f: str) -> datetime.datetime:
    return datetime.datetime.strptime(s, f)


print(repr(parse("2024-03-04 05:06", "%Y-%m-%d %H:%M")))
print(parse("31/12/1999", "%d/%m/%Y").strftime("%A %d %B %Y"))
d = parse("2024-01-02 03:04:05.250-0130", "%Y-%m-%d %H:%M:%S.%f%z")
print(d, d.tzinfo, d.astimezone(datetime.timezone.utc))
print(parse("12:00 AM", "%I:%M %p").hour, parse("12:00 PM", "%I:%M %p").hour)

with warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter("always")
    print(repr(parse("10%", "%d%%")))
    try:
        parse("02-29", "%m-%d")
    except ValueError as e:
        print("ValueError:", e)
    print(repr(parse("2024 03-04", "%Y %m-%d")))
for w in caught:
    print(w.category.__name__, str(w.message).splitlines()[0])
