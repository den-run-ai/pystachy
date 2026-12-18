# The classes of an import cycle that a program does not use are left out as before
import cyb_a

print(cyb_a.Base("b").visit())
