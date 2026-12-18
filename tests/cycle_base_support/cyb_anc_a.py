import cyb_anc_outer


class Base(cyb_anc_outer.Root):
    def visit(self) -> str:
        return "accepted"


import cyb_anc_b  # noqa: E402
