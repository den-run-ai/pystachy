import queue
q = queue.Queue()
for v in [0, "", None, [], 3]:
    q.put(v)
print([bool(q.get()) for _ in range(5)])
