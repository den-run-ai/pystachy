# A path's constructor takes its segments as *args: a list unpacked into it passes them, a tuple
# of the run time's length (it was a compile-time rejection before)
from pathlib import Path

parts = ["a", "b"]
print(Path(*parts))
print(Path("/", *parts, "c.txt").name)
