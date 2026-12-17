# pystachy: dynamic-any
from typing import Any

s: Any = "Hello, World"
print(s.lower(), s.upper(), s.split(", "), s.replace("l", "L", 2), s.find("o"), s.startswith("He"))
print(s.encode(), s[::-1], s.center(20, "*"), "-".join([s, s]), s.count("l"), s.partition(","))
print(f"{s!r:>20}", "%s|%5.2f" % (s, 3.14159), format(s, "^16"))
