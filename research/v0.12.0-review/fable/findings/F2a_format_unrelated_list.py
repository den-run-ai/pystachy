class Stack(list[int]):
    pass


stacks: list[list[int]] = [[0]]
stacks.append(Stack([1]))

table = [[1, 2], [3]]
for row in table:
    print(f"row {row}")
print("first: {}".format(table[0]), format(table[1]), f"{len(stacks)}")
