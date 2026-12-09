#!/usr/bin/env python3
# Submitted as a Dataproc PySpark job, as dataproc_pts_run.py: runs one pps step,
# `-s <step> -c <step>.yaml`, from the one-step config the job ships in its working dir.

import sys

from pps.core import main

if __name__ == '__main__':
    if sys.argv[0].endswith('-script.pyw'):
        sys.argv[0] = sys.argv[0][:-11]
    elif sys.argv[0].endswith('.exe'):
        sys.argv[0] = sys.argv[0][:-4]
    sys.exit(main())
