# error: empty_ifexp_receiver_str.py:6: error: expected list[int], got str
# one arm is a str, which has no append(): rejected, as CPython would raise where that arm is chosen
import sys

xs = []
(xs if len(sys.argv) < 9 else "abc").append(1)
print(xs)
