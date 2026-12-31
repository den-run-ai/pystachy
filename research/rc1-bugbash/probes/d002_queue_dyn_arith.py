import queue
q = queue.Queue()
q.put(7)
q.put(2.5)
a = q.get()
b = q.get()
print(a + b, a * 2, b * 2, a // 2, b // 2, a / 2, -a, abs(-b))
