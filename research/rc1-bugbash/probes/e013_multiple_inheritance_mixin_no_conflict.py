class JsonMixin:
    def to_json(self) -> str:
        return "{" + ", ".join(f'"{k}": {v!r}' for k, v in sorted(self.fields().items())) + "}"

class Model:
    def __init__(self, a: int, b: str) -> None:
        self.a = a
        self.b = b
    def fields(self) -> dict[str, object]:
        return {"a": self.a, "b": self.b}

class User(Model, JsonMixin):
    pass

print(User(1, "x").to_json())
