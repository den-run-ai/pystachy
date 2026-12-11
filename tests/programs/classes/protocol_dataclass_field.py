# A dataclass field annotated with a protocol holds values of two classes; each default_factory list is its own
from dataclasses import dataclass, field
from typing import Protocol


class Pricer(Protocol):
    def price(self, qty: int) -> float: ...


class Flat:
    def price(self, qty: int) -> float:
        return 2.5 * qty


class Bulk:
    def __init__(self, cut: int) -> None:
        self.cut = cut

    def price(self, qty: int) -> float:
        return 2.0 * qty if qty >= self.cut else 3.0 * qty


@dataclass
class Order:
    qty: int
    pricer: Pricer
    tags: list[str] = field(default_factory=list)

    def cost(self) -> float:
        return self.pricer.price(self.qty)


orders = [Order(4, Flat()), Order(10, Bulk(5), ["big"]), Order(2, Bulk(5))]
print([o.cost() for o in orders], orders[1].tags, orders[0].tags is orders[2].tags)
