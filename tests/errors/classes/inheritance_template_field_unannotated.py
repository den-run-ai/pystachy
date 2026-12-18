# error: defaultdict() cannot bind its type variables from the argument for 'default_factory', a <built-in function set>
# (a field that only the object __init__ stores types: its first compiled store, in the class's
# __init__, makes defaultdict(set), whose type nothing there gives; annotating the field gives it one)
from collections import defaultdict


class Base:
    def __init__(self) -> None:
        self.deps = defaultdict(set)


class Sub(Base):
    pass


print(len(Sub().deps))
