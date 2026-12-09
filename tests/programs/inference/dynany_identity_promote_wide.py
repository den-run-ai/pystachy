# Every module of a program that uses dynamic Any tracks numeric identity
# (docs/dynamic-any.md#identity-scope): a number keeps its object across modules, as in CPython.
# The imported module owns the promoting slots; its dynamic helper owns the Any slots.
import wideidentity

wideidentity.run()
