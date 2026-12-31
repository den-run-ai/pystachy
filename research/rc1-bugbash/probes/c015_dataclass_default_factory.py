from dataclasses import dataclass, field

@dataclass
class Cart:
    owner: str
    items: list[str] = field(default_factory=list)
    def add(self, s: str) -> None:
        self.items.append(s)

a = Cart("a"); b = Cart("b")
a.add("x")
print(a, b)
