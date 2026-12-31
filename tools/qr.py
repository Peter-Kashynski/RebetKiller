import sys

import segno

segno.make(sys.argv[1], error="m").terminal(compact=True)
