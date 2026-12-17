# an imported module's class whose field no store types (Pick) is an error only where the program
# uses it: this program does not
from fieldmods.mixed import Fine

print(Fine(3).v)
