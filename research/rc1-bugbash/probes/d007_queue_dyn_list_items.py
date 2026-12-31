import queue
q = queue.Queue()
q.put([1, 2])
q.put((3, 4))
x = q.get()
y = q.get()
x.append(5)
print(x, y, x + list(y), len(y), y[0])
