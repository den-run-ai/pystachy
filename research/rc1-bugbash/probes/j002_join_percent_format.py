def f():
    xs = [3, 4]
    xs.append(2.75)
    for x in xs:
        print("%s %r %d %.1f %5.2f" % (x, x, x, x, x))

f()
