import queue
q = queue.Queue()
q.put((1, "a"))
n, s = q.get()
print(n + 1, s + "b")
