"""Runs several art scripts one after another in a single render slot: Art/kfrun Art/ui/batch.py "ui/logo.py --draft" "icon/appicon.py A" """
import os, subprocess, sys
A = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for j in sys.argv[1:]:
    s, *r = j.split(); print("JOB", j, "exit", subprocess.call([sys.executable, os.path.join(A, s), *r]), flush=True)
