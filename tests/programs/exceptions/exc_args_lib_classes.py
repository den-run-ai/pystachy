# e.args of lib's exception classes, raised as their modules raise them: CPython's (decimal's
# signals, whose args differ, raise NotImplementedError: tests/deviations/exc_args_unknown.py)
import calendar
import csv
import decimal
import getopt
import graphlib
import io
import json
import queue
import re
import shutil
import statistics
import struct

import tomllib
from importlib import metadata


try:
    json.loads('{"a": }')
except json.JSONDecodeError as e:
    print("json", type(e).__name__, e.args)
try:
    tomllib.loads("a = ")
except tomllib.TOMLDecodeError as e:
    print("toml", type(e).__name__, e.args)
try:
    re.compile("(")
except re.error as e:
    print("re", type(e).__name__, e.args)
try:
    struct.unpack("i", b"ab")
except struct.error as e:
    print("struct", type(e).__name__, e.args)
try:
    raise statistics.StatisticsError("no data")
except statistics.StatisticsError as e:
    print("statistics", type(e).__name__, e.args)
try:
    getopt.getopt(["-x"], "a")
except getopt.GetoptError as e:
    print("getopt", type(e).__name__, e.args)
try:
    ts = graphlib.TopologicalSorter({"a": ["b"], "b": ["a"]})
    print(list(ts.static_order()))
except graphlib.CycleError as e:
    print("graphlib", type(e).__name__, e.args)
try:
    calendar.monthrange(2024, 13)
except calendar.IllegalMonthError as e:
    print("calendar", type(e).__name__, e.args)
try:
    queue.Queue().get_nowait()
except queue.Empty as e:
    print("queue", type(e).__name__, e.args)
try:
    shutil.copyfile(__file__, __file__)
except shutil.SameFileError as e:
    print("shutil", type(e).__name__, len(e.args), str(e.args[0]).endswith("are the same file"))
try:
    list(csv.reader(io.StringIO('a,"b'), strict=True))
except csv.Error as e:
    print("csv", type(e).__name__, e.args)
try:
    metadata.version("surely-not-installed-package-xyz")
except metadata.PackageNotFoundError as e:
    print("metadata", type(e).__name__, e.args)
try:
    decimal.Decimal(1) / decimal.Decimal(0)
except decimal.DivisionByZero as e:
    print("decimal", type(e).__name__)
try:
    decimal.Decimal("x")
except decimal.InvalidOperation as e:
    print("decimal-invalid", type(e).__name__)
