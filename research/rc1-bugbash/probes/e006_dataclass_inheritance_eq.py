from dataclasses import dataclass

@dataclass
class A:
    x: int

@dataclass
class B(A):
    y: int = 0

print(B(1, 2), A(1) == A(1), B(1) == B(1, 0), A(1) == B(1))
