import queue
q = queue.Queue()
q.put([3, 1, 2])
q.put("xyz")
q.put({"k": 1})
for _ in range(3):
    it = q.get()
    print(sorted(it), len(it))
