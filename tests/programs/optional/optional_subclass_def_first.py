# The statements after an optional import's imports keep its except clauses (#1504) also where
# they define a function before a statement that may raise: the def statements, which run nothing
# that can raise, and the statements before them run first, and a subclass of ImportError raised
# after them reaches the handler as in CPython, with the functions still defined.
class Missing(ImportError):
    pass


def need(flag: bool) -> str:
    if flag:
        raise Missing("optional backend unavailable")
    return "backend"


try:
    import json

    def helper() -> str:
        return "h"

    backend = need(True)
except ImportError:
    backend = "fallback"
print(backend, json.dumps([1]), helper())

try:
    import json

    LIMIT = 3

    def scaled(n: int = 2) -> int:
        return n * LIMIT

    def loader() -> str:
        return need(True)

    label = loader()
except ImportError as e:
    label = f"caught {type(e).__name__}"
else:
    label += " (else)"
print(label, scaled(), LIMIT)

try:
    import json

    def quiet() -> str:
        return "quiet"

    ok = need(False)
except ImportError:
    ok = "fallback"
else:
    ok += " (else)"
print(ok, quiet())
