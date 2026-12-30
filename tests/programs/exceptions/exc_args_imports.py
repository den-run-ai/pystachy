# a program that reads an exception's args and imports lib's modules whose tables have keys the
# run time cannot box as object values (warnings', of classes; base64's, of bytes): it compiles,
# and the args it reads are CPython's
import base64
import logging
import queue
import threading
import warnings

log = logging.getLogger("x")
q: queue.Queue[int] = queue.Queue()
lock = threading.Lock()
with warnings.catch_warnings():
    warnings.simplefilter("ignore")
print(base64.b64encode(b"hi"), log.name, q.empty(), lock.locked())
counts = {1: "one", 2: "two"}
for k in range(3):
    try:
        if k == 0:
            raise ValueError("a", 1)
        if k == 1:
            print(counts[5])
        raise RuntimeError()
    except Exception as e:
        print(type(e).__name__, e.args)
