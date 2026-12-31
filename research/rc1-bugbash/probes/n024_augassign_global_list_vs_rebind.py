xs = [1]
def mutate() -> None:
    xs.append(2)
def rebind() -> None:
    global xs
    xs = xs + [3]
mutate()
rebind()
print(xs)
