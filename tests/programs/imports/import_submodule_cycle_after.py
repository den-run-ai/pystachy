# Imported first, ya imports xa, whose code imports ya back and ends: ya then reads xa through the
# package, which has it (subcyc.ya, xa)
import subcyc.ya

print(subcyc.ya.later(), subcyc.xa.n)
