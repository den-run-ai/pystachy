import mypy.fixup
from mypy.types import TrivialSyntheticTypeTranslator

t = TrivialSyntheticTypeTranslator()
print(type(t).__name__)
