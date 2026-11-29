#!/bin/sh
# Generate the control node's SSH key once; targets read the public key from the shared volume.
set -e
if [ ! -f /keys/id_ed25519 ]; then
  ssh-keygen -t ed25519 -N "" -C "ansible-control" -f /keys/id_ed25519
fi
chmod 600 /keys/id_ed25519
exec "$@"
