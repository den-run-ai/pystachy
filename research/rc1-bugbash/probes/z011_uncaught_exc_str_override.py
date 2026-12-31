class E(Exception):
    def __str__(self) -> str:
        return "custom text"

print("before")
raise E()
