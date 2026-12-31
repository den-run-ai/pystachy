from dataclasses import dataclass, fields, astuple, asdict

@dataclass
class In:
    a: int

@dataclass
class Out:
    name: str
    inner: In

o = Out("n", In(5))
print([f.name for f in fields(o)], astuple(o), asdict(o), o)
