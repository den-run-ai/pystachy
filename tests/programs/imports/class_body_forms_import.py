# An imported module's class whose body binds a name to None that a subclass binds again, chains
# an assignment and reads names it binds before to values that are no constants.
from class_body_support.forms import Cases, More

print(Cases.CASES, Cases.M, Cases.L, Cases.tol, Cases.rel, Cases.first, More.first, More().first)
