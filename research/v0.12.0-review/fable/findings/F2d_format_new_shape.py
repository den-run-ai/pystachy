class Stack(list[int]):
    pass


made = [[i] for i in range(2)]
made.append(Stack([1, 2]))
print([f"{x}" for x in made], [f"{x!r}" for x in made], ["{}".format(x) for x in made], [format(x) for x in made])
x = made[0]
y = made[2]
print(f"{x} {y} {made[1]} {made}")
