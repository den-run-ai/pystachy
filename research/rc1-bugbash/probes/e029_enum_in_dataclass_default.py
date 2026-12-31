from dataclasses import dataclass
from enum import Enum

class St(Enum):
    NEW = "new"
    OLD = "old"

@dataclass
class Rec:
    name: str
    st: St = St.NEW

r = Rec("a")
r2 = Rec("b", St.OLD)
print(r, r2.st.value, r.st is St.NEW)
