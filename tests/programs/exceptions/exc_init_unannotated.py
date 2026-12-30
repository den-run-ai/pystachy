# An exception class is no class template, as a handler cannot know which specialization it
# caught: one class, whose __init__'s parameter takes the int that the raise passes. It was an
# error ("needs a type annotation") before
class Oops(Exception):
    def __init__(self, x) -> None:
        self.x = x


raise Oops(1)
