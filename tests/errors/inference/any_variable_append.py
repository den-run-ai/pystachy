# error: expected int, got str: 'values' holds int items; annotate it with their union (values: list[int | str] = ...)
from typing import Any

values: list[Any] = [1]
values.append("text")
