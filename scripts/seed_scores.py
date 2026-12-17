import sys
from database import restore

if __name__ == "__main__":
    restore(*sys.argv[1:])
