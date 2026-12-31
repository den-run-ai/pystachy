import tempfile, os
td = tempfile.TemporaryDirectory(prefix="pp_", suffix="_ss")
base = os.path.basename(td.name)
print(base.startswith("pp_"), base.endswith("_ss"), os.path.isdir(td.name))
td.cleanup()
print(os.path.exists(td.name))
