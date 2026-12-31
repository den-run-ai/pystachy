def f(flag):
    acc = None
    if flag:
        acc = []
        acc.append("x")
    return acc

print(f(True), f(False))
