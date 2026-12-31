import queue
q = queue.Queue()
lst = [1]
q.put(lst)
q.put(None)
a = q.get()
b = q.get()
print(a is lst, b is None, a == [1])
