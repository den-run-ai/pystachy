import queue
q = queue.Queue()
q.put(10)
q.put(3)
a = q.get()
b = q.get()
print(f"{a / b:.3f} {a % b} {a ** b} {divmod(a, b)} {round(a / b, 1)}")
