class Conf:
    mode = "dev"
    @classmethod
    def set_mode(cls, m: str) -> None:
        cls.mode = m
    def show(self) -> str:
        return self.mode

c = Conf()
Conf.set_mode("prod")
print(c.show(), Conf.mode)
