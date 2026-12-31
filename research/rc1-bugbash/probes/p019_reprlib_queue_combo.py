import reprlib, queue

q = queue.Queue()
for i in range(20):
    q.put(i * i)
items = []
while not q.empty():
    items.append(q.get())
print(reprlib.repr(items), len(items))
