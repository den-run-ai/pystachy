# pystachy: dynamic-any
import inert_caller

# An identity-inert module's numbers reach tracking code by value, with no companion
# box: an optional or union number that a parameter's dynamic slot takes gets its
# box there, never a null Any value.
print(inert_caller.run("70000"))
print(inert_caller.run(""))
print(inert_caller.run("word"))
