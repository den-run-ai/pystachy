import queue

def double(n: int) -> int:
    return n * 2

q = queue.Queue()
q.put("oops")
try:
    print(double(q.get()))
except TypeError as e:
    print("TypeError")
