from dataclasses import dataclass
from pystachy_json import decode
from workload import run


@dataclass
class Detail:
    name: str
    tags: list[str]


@dataclass
class Event:
    id: int
    amount: int
    detail: Detail
    active: bool
    weight: float | None


def load(text: str) -> list[Event]:
    return decode(text, list[Event])


run(load)
