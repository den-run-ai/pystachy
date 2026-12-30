# error: class attribute 'test_x' = None hides method test_x() of Base (not supported: CPython's lookup finds None, not the method)
class Base:
    def test_x(self) -> int:
        return 1


class Sub(Base):
    test_x = None


print(Sub.test_x)
