# The base read through a module that binds it by a star import of a re-export: unbound
# there where a function's import runs the class's module first, though its own module has
# made the class
import cyb_rx_a
import cyb_rx_b

print(cyb_rx_b.Mid().visit())
