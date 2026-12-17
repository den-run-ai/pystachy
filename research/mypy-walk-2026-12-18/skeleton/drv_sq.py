import mypy.fixup
from mypy.type_visitor import BoolTypeQuery, ANY_STRATEGY

t = BoolTypeQuery(ANY_STRATEGY)
print(type(t).__name__)
