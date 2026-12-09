# pystachy: dynamic-any
import inert_scope

# No numeric value crosses the module boundary; list search/equality in the marked
# module observes the shared NaN, as in CPython.
print(inert_scope.observes())
