src = [1, 2, 3]

def gen():
    for x in src:
        if x == 2:
            src.append(4)
        yield x

print(list(gen()))
