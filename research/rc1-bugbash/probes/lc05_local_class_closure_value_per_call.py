def make(prefix: str):
    class Greeter:
        def greet(self, name: str) -> str:
            return prefix + name
    return Greeter()

g1 = make("Hi ")
g2 = make("Yo ")
print(g1.greet("a"), g2.greet("b"), g1.greet("c"))
