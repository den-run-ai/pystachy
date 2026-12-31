name = "Ann"
n = 3
print("%s has %d items (%.1f%%)" % (name, n, 37.5))
print("{0:>6}|{1:^7}|{0:<6}".format(name, n))
print(f"{name!r:>8} {n:04d} {n/7:.3%}")
