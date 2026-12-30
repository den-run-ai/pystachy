# An imported module's class that the program does not use, which Pystachy leaves out, may read
# names its body binds before: evaluating them calls none of the program's code.
import class_body_support.leftout

print(class_body_support.leftout.VALUE)
