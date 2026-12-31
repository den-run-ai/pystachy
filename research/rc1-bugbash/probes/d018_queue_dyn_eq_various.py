import queue
q = queue.Queue()
for v in [1, 1.0, True, "1"]:
    q.put(v)
vals = [q.get() for _ in range(4)]
print([v == 1 for v in vals], [v == "1" for v in vals], vals.count(1))
