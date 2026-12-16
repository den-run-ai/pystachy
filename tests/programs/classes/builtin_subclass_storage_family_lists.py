# Once a Stack is stored among the list[int] items of one list, every list[list[int]] holds
# Stack | list[int] items (#1804). Each way of making such a list boxes the items it adds,
# whatever type the code that made them gave them first.
class Stack(list[int]):
    pass


sink: list[list[int]] = []


def widen() -> None:
    sink.append(Stack([9]))


def names(xs: list[list[int]]) -> list[str]:
    return [type(x).__name__ for x in xs]


widen()
shown = [[1], [2, 3]]
shown.append(Stack([4]))
print(names(shown), shown)
made = [[i] for i in range(3)]
made.append(Stack([4]))
print(names(made), made)
mapped = list(map(lambda i: [i], range(2)))
mapped.append(Stack([5]))
print(names(mapped), mapped)
starred = [*shown, [6]]
print(names(starred), starred[2] is shown[2])
repeated = [[1]] * 2
repeated.append(Stack([7]))
print(names(repeated), repeated[0] is repeated[1])
joined = [[1]] + made[:1]
joined.append(Stack([8]))
print(names(joined), names(sorted(joined)), names(made.copy()))
