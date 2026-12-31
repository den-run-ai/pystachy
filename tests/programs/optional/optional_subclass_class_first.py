# A class statement after an optional import's imports, whose body runs nothing that can raise,
# runs before the statements that keep the except clauses (#1504): a subclass of ImportError raised
# by creating an object of it reaches the handler, and the class stays defined, as in CPython.
class Missing(ImportError):
    pass


try:
    import json

    class Backend:
        kind = "json"

        def __init__(self, ready: bool) -> None:
            if not ready:
                raise Missing("not ready")
            self.ready = ready

    b = Backend(False)
    state = "ready"
except ImportError as e:
    state = f"fallback: {e}"
print(state, Backend.kind, Backend(True).ready, json.dumps(Backend.kind))
