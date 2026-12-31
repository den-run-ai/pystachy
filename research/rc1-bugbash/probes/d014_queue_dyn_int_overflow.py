import queue
q = queue.Queue()
q.put(2**62)
x = q.get()
try:
    print(x * 4)
except OverflowError:
    print("OverflowError")
print(x + 1)
