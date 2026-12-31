# issubclass() of a class deriving from list or dict and that container's class, named or read
# through a class object, alone or in a tuple: True, as for any base.
class Stack(list[int]):
    pass


class Table(dict[str, int]):
    pass


class Plain:
    pass


print(issubclass(Stack, list), issubclass(Table, dict), issubclass(Stack, dict), issubclass(Plain, list))
print(issubclass(Stack, (dict, list)), issubclass(Table, (int, str)), issubclass(Table, object))
print(issubclass(type(Stack()), list), issubclass(type(Table()), (list, dict)))
k = Stack
print(issubclass(k, list), issubclass(k, dict))


def derives(c: type) -> bool:
    return issubclass(c, dict)


print(derives(Table), derives(Stack), derives(Plain), derives(int), derives(dict))
