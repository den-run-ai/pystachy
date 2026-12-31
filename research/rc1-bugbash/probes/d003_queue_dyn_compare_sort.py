import queue
q = queue.Queue()
for v in [3, 1.5, 2]:
    q.put(v)
items = []
while not q.empty():
    items.append(q.get())
print(sorted(items), max(items), min(items), items[0] > items[1])
