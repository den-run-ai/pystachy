# pystachy: dynamic-any
import inert_caller

# A module that carries the old identity-inert marker, an ordinary comment (#1942), passes
# optional and union numbers to tracking code: a parameter's dynamic slot gets the number's
# object, never a null Any value.
print(inert_caller.run("70000"))
print(inert_caller.run(""))
print(inert_caller.run("word"))
