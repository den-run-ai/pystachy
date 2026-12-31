from dataclasses import dataclass, asdict, replace

@dataclass
class Emp:
    name: str
    salary: int
    def raise_(self, pct: int) -> "Emp":
        return replace(self, salary=self.salary * (100 + pct) // 100)

e = Emp("a", 1000)
print(e.raise_(10), asdict(e), e == Emp("a", 1000))
