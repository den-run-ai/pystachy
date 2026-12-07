# error: a list[str] cannot become an Any value: its items are typed, and Any's containers hold Any items (make it a list[Any] from the start, or copy it)
# pystachy: dynamic-any
# == of an Any value and a typed list of str would compare a copy of the list, which misses
# what the items' __eq__ changes in the list meanwhile: rejected, where is gives False
from typing import Any

names = ["a", "b"]
held: Any = ["a", "b"]
print(held is names)
print(held == names)
