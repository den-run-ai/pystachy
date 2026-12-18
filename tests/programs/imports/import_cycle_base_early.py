# The base is read where the class statement runs: a function's import that runs the module's
# code before the base's own statement finds it unbound, as CPython does (cyb_h.go, called by
# cyb_e above its Base); the module-level import then runs that code again
import cyb_e

print(cyb_e.first)
print(cyb_e.Sub().visit())
