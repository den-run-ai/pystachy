import mypy.fixup
from mypy.expandtype import ExpandTypeVisitor

v = ExpandTypeVisitor({})
print(type(v).__name__)
