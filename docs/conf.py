import os
import sys

sys.path.insert(0, os.path.abspath(".."))

project = "CTFd"
author = "SWAPD451 team"
release = "2.0"
extensions = ["sphinx.ext.autodoc"]
exclude_patterns = ["_build"]
html_theme = "alabaster"
