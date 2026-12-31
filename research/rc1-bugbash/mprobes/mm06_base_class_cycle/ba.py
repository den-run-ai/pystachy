class Base:
    def who(self) -> str:
        return "base"

import bb

class Child(bb.Mid):
    pass
