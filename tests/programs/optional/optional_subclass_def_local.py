# In a function or a method, a def statement after an optional import's imports and before a
# statement that may raise keeps the except clauses for the statements after it (#1504): the
# subclass of ImportError they raise reaches the handler, as in CPython.
class Missing(ImportError):
    pass


def need(flag: bool) -> str:
    if flag:
        raise Missing("unavailable")
    return "backend"


def setup(flag: bool) -> str:
    try:
        import json

        def helper() -> str:
            return "+h"

        backend = need(flag) + helper()
    except ImportError:
        backend = "fallback"
    return backend


class Service:
    def __init__(self) -> None:
        self.name = "none"

    def start(self, flag: bool) -> str:
        try:
            import json

            def tag(s: str) -> str:
                return "<" + s + ">"

            self.name = tag(need(flag))
        except ImportError as e:
            self.name = f"fallback {type(e).__name__}"
        return self.name


print(setup(True), setup(False))
s = Service()
print(s.start(True), s.start(False))
