import bisect, heapq

def f():
    xs = [1, 3]
    xs.append(2.5)
    xs.sort()
    bisect.insort(xs, 2)
    print(xs, bisect.bisect(xs, 2.5))
    heapq.heapify(xs)
    print(heapq.heappop(xs), heapq.heappop(xs))

f()
