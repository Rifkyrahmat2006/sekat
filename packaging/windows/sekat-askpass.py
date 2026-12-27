import os
import sys

from sekat import secrets

sys.stdout.buffer.write(secrets.get(os.environ["SEKAT_ASKPASS_ID"]).encode() + b"\n")
