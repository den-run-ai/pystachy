import heapq
a = ["apple", "kiwi"]
b = ["fig", "banana"]
print(list(heapq.merge(sorted(a, key=len), sorted(b, key=len), key=len)))
print(list(heapq.merge([5, 3, 1], [4, 2], reverse=True)))
