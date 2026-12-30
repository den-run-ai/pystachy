# a module whose optional import defines a function before a call that raises a subclass of
# ImportError (tests/programs/optional/optional_subclass_def_module.py)
from loader.subimp.errors import Missing


def need(flag: bool) -> str:
    if flag:
        raise Missing("unavailable")
    return "backend"


try:
    import json

    def helper() -> str:
        return "helper"

    backend = need(True)
except ImportError:
    backend = "fallback"
