import queue
q = queue.Queue()
for v in [1, 2, 1, 3.0, 3]:
    q.put(v)
s = set()
while not q.empty():
    s.add(q.get())
print(sorted(s), len(s))
