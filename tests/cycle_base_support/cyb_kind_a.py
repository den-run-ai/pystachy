from dataclasses import dataclass


class MyErr(Exception):
    pass


@dataclass
class P:
    x: int


class Box:
    def __init__(self, v):
        self.v = v

    def get(self):
        return self.v


import cyb_kind_b  # noqa: E402
