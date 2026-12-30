# Documented deviation (#1504): a def statement after a statement that may raise, among the
# statements after an optional import's imports, would run only where nothing before it raises,
# and module code does not compile a def in a compound statement. The site keeps no except clause,
# and a subclass of ImportError raised before the def ends the program. CPython runs the handler
# and prints "fallback [1]". (A def before the statement that raises keeps them:
# tests/programs/optional/optional_subclass_def_first.py.)
class Missing(ImportError):
    pass


def need(flag: bool) -> str:
    if flag:
        raise Missing("unavailable")
    return "backend"


try:
    import json

    backend = need(True)

    def helper() -> str:
        return "h"
except ImportError:
    backend = "fallback"
print(backend, json.dumps([1]))
