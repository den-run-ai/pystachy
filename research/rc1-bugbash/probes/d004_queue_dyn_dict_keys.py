import queue
q = queue.Queue()
for v in [1, 1.0, 2, "2"]:
    q.put(v)
d = {}
while not q.empty():
    k = q.get()
    d[k] = d.get(k, 0) + 1
print(d)
