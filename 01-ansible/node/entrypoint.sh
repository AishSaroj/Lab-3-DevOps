#!/bin/sh
# Wait for the control node's public key, authorise it, then run sshd in the foreground.
set -e
echo "waiting for /keys/id_ed25519.pub ..."
while [ ! -f /keys/id_ed25519.pub ]; do sleep 1; done
install -d -m 700 -o ansible -g ansible /home/ansible/.ssh
install -m 600 -o ansible -g ansible /keys/id_ed25519.pub /home/ansible/.ssh/authorized_keys
exec /usr/sbin/sshd -D -e
