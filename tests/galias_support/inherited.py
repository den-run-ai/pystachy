from types import GenericAlias


class Root:
    __class_getitem__ = classmethod(GenericAlias)

    def __init__(self, label: str) -> None:
        self.label = label


class Child(Root):
    pass
