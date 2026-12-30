# error: cannot infer what 'Bag' objects hold before an item is stored in one: name it in the base (class Bag(set[T]))
class Bag(set):
    pass


print(len(Bag()), repr(Bag()))
