# A rebinding that joins an empty set shows nothing of what s holds: the add after it types it.
s = set()
s = s | set()
s.add(3)
print(sorted(s))
