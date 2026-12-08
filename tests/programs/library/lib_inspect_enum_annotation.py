# An enum class as an annotation: formatannotation() writes it as CPython writes a class, by its
# module and qualified name (a flag class's too), and so does a parameter's str()
import enum
import inspect


class Color(enum.Enum):
    RED = 1


class Perm(enum.Flag):
    R = 4


p = inspect.Parameter("c", inspect.Parameter.KEYWORD_ONLY, annotation=Color, default=Color.RED)
print(p.name, p.default, p.annotation is Color)
print(inspect.formatannotation(Color), inspect.formatannotation(Color, "__main__"))
print(inspect.formatannotation(Perm))
print(p)
