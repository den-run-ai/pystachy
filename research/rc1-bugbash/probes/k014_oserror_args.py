try:
    open("/nonexistent/dir/file.txt")
except OSError as e:
    print(e.args, e.errno == e.args[0], type(e).__name__)
