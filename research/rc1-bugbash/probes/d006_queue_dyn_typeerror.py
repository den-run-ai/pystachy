import queue
q = queue.Queue()
q.put("a")
q.put(1)
a = q.get()
b = q.get()
try:
    print(a + b)
except TypeError as e:
    print("TypeError", e)
