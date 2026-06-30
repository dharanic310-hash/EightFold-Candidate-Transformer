import os
import sys

# Automatically inject the project root directory into Python's import search path.
# This ensures running `pytest` directly from the terminal works out of the box.
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))
