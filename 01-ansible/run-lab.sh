#!/bin/bash
# Runs the whole Ansible experiment inside the control node and prints each command before its output.
#   docker exec ansible-control bash /ansible/run-lab.sh
export ANSIBLE_FORCE_COLOR=0 PY_COLORS=0
cd /ansible
run() { echo; echo "\$ $*"; "$@"; }

sleep 3
run ansible --version
run ansible-inventory --graph
run ansible all -m ping
run ansible-playbook playbooks/ping.yml
run ansible-playbook playbooks/site.yml --syntax-check
echo; echo "################ FIRST RUN (applies configuration) ################"
run ansible-playbook playbooks/site.yml
echo; echo "################ SECOND RUN (idempotency check: expect changed=0) ################"
run ansible-playbook playbooks/site.yml
run ansible webservers -b -a "supervisorctl status"
run ansible webservers -a "cat /etc/motd"
run ansible-playbook playbooks/toggle-flag.yml -e flag=new_ui_banner -e enabled=true
