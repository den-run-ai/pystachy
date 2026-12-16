# Builtins supply global names inside the module, never its missing attributes.
import hidden_abs

print(hidden_abs.run())
try:
    print(hidden_abs.abs(-3))
except AttributeError:
    print("missing attribute")
