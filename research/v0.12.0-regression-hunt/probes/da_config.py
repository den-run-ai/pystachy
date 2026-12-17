# pystachy: dynamic-any
from typing import Any

def get(cfg: Any, path: str, default: Any = None) -> Any:
    cur = cfg
    for part in path.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return default
    return cur


cfg: Any = {"db": {"host": "x", "port": 5432, "opts": [1, 2]}, "debug": True, "ratio": 0.5}
print(get(cfg, "db.host"), get(cfg, "db.port") + 1, get(cfg, "db.opts")[1], get(cfg, "nope", 7), get(cfg, "debug"))
cfg["db"]["port"] += 1
cfg["new"] = [get(cfg, "ratio") * 2]
print(cfg, len(cfg), sorted(cfg))
