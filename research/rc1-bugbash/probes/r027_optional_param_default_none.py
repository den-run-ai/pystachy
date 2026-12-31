def greet(name: str | None = None, punct: str = "!") -> str:
    return f"Hello, {name or 'world'}{punct}"

print(greet(), greet("ann"), greet(punct="?"))
