# error: cannot infer the type of field 'v' here, before the program assigns it; annotate it (self.v: T = ...) (compiling fieldmods.mixed.Sub.m() for the call at
from fieldmods.mixed import Base

bs: list[Base] = [Base(), Base()]
print(sum(b.m() for b in bs))
