from dataclasses import dataclass

import cyb_kind_a


class SubErr(cyb_kind_a.MyErr):
    pass


@dataclass
class Q(cyb_kind_a.P):
    y: int = 0


class Tagged(cyb_kind_a.Box):
    def tag(self) -> str:
        return "tagged"
