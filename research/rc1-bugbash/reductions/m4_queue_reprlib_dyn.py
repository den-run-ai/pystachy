import queue, reprlib
q = queue.Queue()
q.put(3)
print(reprlib.repr([q.get()]))
