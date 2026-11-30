import sys, os
from email_desk import *
root = Path(sys.argv[1]); mode = sys.argv[2]
def tr(host, port, sender, rcpts, data):
    if mode == 'die-before-smtp':
        os._exit(9)                       # killed after pending-save, before any submission
    (root / 'smtp-delivered.eml').write_bytes(data)   # fake server accepted and stored the message
    if mode == 'die-after-accept':
        os._exit(9)                       # killed after acceptance, before 'sent' is saved
send(root, tr)
