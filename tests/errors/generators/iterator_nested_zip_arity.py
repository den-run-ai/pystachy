# error: cannot unpack tuple[int,tuple[int,int]] into 3 targets
for k, a, b in enumerate(zip([1, 2], [3, 4])):
    print(k, a, b)
