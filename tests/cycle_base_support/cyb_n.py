import cyb_m


class Expand(cyb_m.Translator):
    def visit_int(self, n: int) -> str:
        return "expand+" + super().visit_int(n)
