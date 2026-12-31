# pystachy: dynamic-any
class E(Exception):
    def __init__(self, payload):
        super().__init__(payload)
        self.payload = payload

for p in [1, "s", [1, 2], None]:
    try:
        raise E(p)
    except E as e:
        print(e.payload, e.args)
