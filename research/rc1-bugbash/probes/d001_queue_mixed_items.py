import queue
q = queue.Queue()
for v in [1, 2.5, "s", None, True]:
    q.put(v)
while not q.empty():
    x = q.get()
    print(repr(x), type(x).__name__)
