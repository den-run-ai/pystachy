class Base:
    def act(self) -> str:
        return "base"
    def run(self) -> str:
        return self.act()
def other(self: Base) -> str:
    return "other"
class Sub(Base):
    act = other
class Sub2(Base):
    def act(self) -> str:
        return "sub2"
print(Base().run(), Sub().run(), Sub2().run(), [x.run() for x in [Base(), Sub(), Sub2()]])
