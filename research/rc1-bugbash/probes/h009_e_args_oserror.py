import os
try:
    os.remove("/nonexistent_dir_xyz/file")
except OSError as e:
    print(e.args, type(e).__name__)
