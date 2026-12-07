# Documented deviation (docs/dynamic-any.md#identity-scope): a number crosses by value between code
# that tracks numeric identity and code that does not, so the identities CPython keeps across that
# boundary (is, id()) are new objects here; every value is CPython's.
# The imported module owns the promoting slots; its dynamic helper owns the Any slots.
import wideidentity

wideidentity.run()
