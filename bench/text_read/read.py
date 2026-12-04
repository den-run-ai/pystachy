"""Read PATH repeatedly, or emit the complete text for independent output validation.

Usage: read.py PATH REPETITIONS ENCODING NEWLINE MODE
NEWLINE is 'none' or 'keep'; MODE is 'measure' or 'output'. The timer includes
open/read/close, excluding the length and prefix/suffix witnesses printed afterward.
"""
import sys
from time import perf_counter

path = sys.argv[1]
repetitions = int(sys.argv[2])
encoding = sys.argv[3]
newline = None if sys.argv[4] == "none" else ""
mode = sys.argv[5]
if repetitions < 1 or mode not in ["measure", "output"] or sys.argv[4] not in ["none", "keep"]:
    raise ValueError("expected positive repetitions, none/keep and measure/output")
text = ""
total = 0
elapsed = 0.0
for _ in range(repetitions):
    start = perf_counter()
    with open(path, encoding=encoding, newline=newline) as f:
        text = f.read()
    elapsed += perf_counter() - start
    total += len(text)
if mode == "output":
    print(text, end="")
else:
    print(total, repr(text[:32]), repr(text[-32:]))
    print("seconds", elapsed)
