# heapq.merge() of no iterables merges to nothing (#2301), with a key and reversed too.
import heapq

print(list(heapq.merge()))
print(list(heapq.merge(key=len)), list(heapq.merge(reverse=True)), sorted(heapq.merge()))
for x in heapq.merge():
    print("never", x)
print(list(heapq.merge([1, 3], [2])), list(heapq.merge([3, 1], [2], reverse=True)))
print(list(heapq.merge(["b"], ["a", "c"], key=str.lower)), list(heapq.merge([5])))
