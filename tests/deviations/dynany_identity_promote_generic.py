# Documented deviation (docs/dynamic-any.md#identity-scope): a number crosses by value between code
# that tracks numeric identity and code that does not, so the identities CPython keeps across that
# boundary (is, id()) are new objects here; every value is CPython's.
# No opt-in here: the python-int gate promotes only this caller, not plaincells.
import intidentity
import plaincells

value = int("16000")
reader = plaincells.capture_pair(value, -value)
intidentity.churn()
reader()
read_identity = plaincells.capture_identity(value)
intidentity.keep(value)
intidentity.churn()
read_identity()
intidentity.check("generic captured identity")
