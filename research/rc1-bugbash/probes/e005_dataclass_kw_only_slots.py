from dataclasses import dataclass, field

@dataclass(kw_only=True)
class Opts:
    width: int = 80
    tags: list[str] = field(default_factory=list)

@dataclass(slots=True)
class P:
    x: int
    y: int = 0

o = Opts(width=10)
o.tags.append("a")
print(o, P(1), P(2, 3).y)
