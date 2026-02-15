import sys
import os
print("Python Executable:", sys.executable)
print("CWD:", os.getcwd())
print("Path:", sys.path)
try:
    import numpy
    print("Numpy File:", numpy.__file__)
    print("Numpy Version:", numpy.__version__)
except ImportError as e:
    print("Numpy Import Error:", e)
