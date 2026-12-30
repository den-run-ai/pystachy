# error: DivisionByZero.args is not supported: CPython's decimal gives its exceptions other args than lib's port of it keeps; read str(e) or repr(e)
# where a name can only hold such an exception, reading its args is rejected where it is compiled
import decimal

try:
    print(decimal.Decimal(1) / decimal.Decimal(0))
except decimal.DivisionByZero as e:
    print(e.args)
