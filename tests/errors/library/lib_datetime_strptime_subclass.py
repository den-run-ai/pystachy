# error: calling class method D.strptime() is not supported: it uses cls
# A subclass's strptime() would return the subclass's object (CPython prints D 2024 5 6), but the
# class method is compiled only for datetime, which defines it: rejected rather than miscompiled
from datetime import datetime


class D(datetime):
    pass


d = D.strptime("2024-05-06", "%Y-%m-%d")
print(type(d).__name__, d.year, d.month, d.day)
