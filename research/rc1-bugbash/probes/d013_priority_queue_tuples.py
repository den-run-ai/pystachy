import queue
q = queue.PriorityQueue()
q.put((2, "b"))
q.put((1, "a"))
q.put((2, "a"))
print([q.get() for _ in range(3)])
