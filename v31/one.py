"""Run a single training arm without a separate scheduler process (lower memory)."""
import sys
from train31 import worker
if __name__=='__main__':
    assert len(sys.argv)==2
    worker(sys.argv[1])
