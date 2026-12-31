class Stack(list):
    def peek(self):
        return self[-1]

class Table(dict):
    pass

s = Stack([1, 2, 3])
print(s.peek(), issubclass(Stack, list), issubclass(Table, dict), issubclass(Stack, dict))
