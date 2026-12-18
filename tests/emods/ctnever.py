# a class template whose field only its first compiled store types (what __neg__ returns), beside one
# whose parameter types it (tests/programs/classes/class_template_mod.py)


class _Neg:
    def __neg__(self) -> int:
        return 0


class Never:
    def __init__(self, v):
        self.v = -_Neg()


class Fine:
    def __init__(self, v):
        self.v = v
