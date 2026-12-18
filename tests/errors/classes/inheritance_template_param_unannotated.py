# error: defaultdict() cannot bind its type variables from the argument for 'default_factory', a <built-in function list>
# (the class that the hierarchy's __init__ takes stores defaultdict(list) into a field that
# nothing annotates: the field's first compiled store makes the object, whose type nothing there
# gives, as the item fill comes after it; annotating the field gives it one)
from collections import defaultdict


class Errors:
    def __init__(self) -> None:
        self.recorded = defaultdict(list)
        self.recorded["k"].append("v")


class Visitor:
    def __init__(self, errors: Errors) -> None:
        self.errors = errors


class Checker(Visitor):
    pass


print(len(Checker(Errors()).errors.recorded))
