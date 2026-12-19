# A program that does not use an imported class that declares an Iterable field compiles as it
# did before the field was supported (#1404): only a program that was rejected is compiled with
# such fields as stored interfaces.
from iterable_field_support.reports import plural

print(plural(1, "error"), plural(3, "note"))
