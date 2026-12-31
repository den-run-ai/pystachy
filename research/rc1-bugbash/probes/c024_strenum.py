from enum import StrEnum

class Mode(StrEnum):
    READ = "r"
    WRITE = "w"

def opener(m: str) -> str:
    return m + "b" + m.upper() + m[0]

print(opener(Mode.READ), Mode.WRITE.upper(), list(Mode.READ), "r" == Mode.READ)
