# Documented deviation: datetime.strptime()'s DeprecationWarning of a day of month without a year
# shows at "<sys>", line 0, as every warning does (tests/deviations/lib_warnings_location.py):
# CPython shows it at the line of the program's call, with that line's source
from datetime import datetime

print(repr(datetime.strptime("03-04", "%m-%d")))
print(repr(datetime.strptime("2024 03-04", "%Y %m-%d")))
