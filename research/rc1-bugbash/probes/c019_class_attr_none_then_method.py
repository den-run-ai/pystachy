class Conn:
    host = None
    port = 80
    def open(self, h: str) -> str:
        self.host = h
        return f"{self.host}:{self.port}"

c = Conn()
print(c.host)
print(c.open("db"))
print(c.host, Conn.host)
