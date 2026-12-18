# error: typing.Optional[...] takes one argument
from typing import Optional, cast

print(cast(Optional[int, str], 1))
