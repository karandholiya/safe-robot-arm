"""Safe language control for a SIMULATED robot arm. Not a medical device."""

import os

# Must be set before numpy is loaded. Its maths library otherwise reserves about 450 MB, a
# buffer for every processor core, and all matrices here are far too small to need several
# cores. Processes started from here inherit the setting.
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
