# Documented deviation (docs/dynamic-any.md#identity-scope): a number crosses by value between code
# that tracks numeric identity and code that does not, so the identities CPython keeps across that
# boundary (is, id()) are new objects here; every value is CPython's.
# No opt-in here: the python-int gate promotes this entry module independently.
import intidentity


def twice(value: int) -> None:
    intidentity.keep(value)
    intidentity.churn()
    intidentity.keep(value)
    intidentity.check("parameter twice")


def once(value: int) -> None:
    intidentity.churn()
    intidentity.keep(value)


twice(int("4000"))
value = int("4000")
intidentity.keep(value)
once(value)
intidentity.check("caller to parameter")
