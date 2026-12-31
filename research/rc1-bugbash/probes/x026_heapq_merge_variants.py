import heapq
print(list(heapq.merge([1, 4, 7], [2, 5], [3, 6, 9])))
print(list(heapq.merge(["z", "yy"], ["xxx"], key=lambda s: -len(s))))
print(list(heapq.merge([9, 5], [8, 1], key=lambda x: x, reverse=True)))
print(list(heapq.merge()))
