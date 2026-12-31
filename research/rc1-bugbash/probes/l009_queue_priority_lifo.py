import queue
pq: queue.PriorityQueue[int] = queue.PriorityQueue()
for x in [5, 1, 3]:
    pq.put(x)
print([pq.get() for _ in range(3)])
lq: queue.LifoQueue[str] = queue.LifoQueue()
for s in "abc":
    lq.put(s)
print([lq.get() for _ in range(3)])
