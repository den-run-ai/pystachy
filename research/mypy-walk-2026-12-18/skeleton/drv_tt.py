import mypy.fixup
from mypy.type_visitor import TypeTranslator

t = TypeTranslator()
print(type(t).__name__)
