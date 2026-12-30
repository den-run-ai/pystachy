# A rebinding that adds an empty list shows nothing of what xs holds: the append after it types it.
xs = []
xs = xs + []
xs.append(2)
print(xs)
