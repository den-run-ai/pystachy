from dataclasses import dataclass
import json
from math import isfinite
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


def integer(value) -> int:
    if isinstance(value, bool):
        raise ValueError("expected int")
    if isinstance(value, int):
        return value
    raise ValueError("expected int")


def load(text: str) -> list[Event]:
    values = json.loads(text)
    if not isinstance(values, list):
        raise ValueError("expected array")
    events: list[Event] = []
    for value in values:
        if not isinstance(value, dict):
            raise ValueError("expected object")
        if len(value) != 5:
            raise ValueError("expected five fields")
        identifier = integer(value["id"])
        amount = integer(value["amount"])
        active = value["active"]
        if not isinstance(active, bool):
            raise ValueError("expected bool")
        raw_weight = value["weight"]
        weight: float | None = None
        if isinstance(raw_weight, bool):
            raise ValueError("expected float or null")
        if isinstance(raw_weight, float):
            weight = raw_weight
        elif isinstance(raw_weight, int):
            weight = float(raw_weight)
        elif raw_weight is not None:
            raise ValueError("expected float or null")
        if weight is not None and not isfinite(weight):
            raise ValueError("expected finite float")
        raw_detail = value["detail"]
        if not isinstance(raw_detail, dict) or len(raw_detail) != 2:
            raise ValueError("expected detail object")
        name = raw_detail["name"]
        if not isinstance(name, str):
            raise ValueError("expected name")
        raw_tags = raw_detail["tags"]
        if not isinstance(raw_tags, list):
            raise ValueError("expected tags")
        tags: list[str] = []
        for tag in raw_tags:
            if not isinstance(tag, str):
                raise ValueError("expected tag")
            tags.append(tag)
        events.append(Event(identifier, amount, Detail(name, tags), active, weight))
    return events


run(load)
