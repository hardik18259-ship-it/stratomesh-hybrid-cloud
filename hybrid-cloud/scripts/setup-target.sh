#!/usr/bin/env bash
# Run on a dedicated Ubuntu TARGET VM, NOT on your laptop/host or Jenkins controller.
set -euo pipefail
[[ "$(id -u)" -eq 0 ]] || { echo "Run with sudo"; exit 1; }
kind="${1:-}"; runtime="${2:-docker}"; controller_ip="${3:-}"
[[ "$kind" == private || "$kind" == public ]] || { echo "Usage: sudo $0 private|public docker|k3s CONTROLLER_IPV4_CIDR"; exit 1; }
[[ "$runtime" == docker || "$runtime" == k3s ]] || exit 1
python3 -c 'import ipaddress,sys; ipaddress.IPv4Network(sys.argv[1],strict=False)' "$controller_ip"
apt-get update
apt-get install -y docker.io openssh-server curl python3 ufw
systemctl enable --now docker ssh
id deploy >/dev/null 2>&1 || useradd -m -s /bin/bash deploy
usermod -aG docker deploy
install -d -m 700 -o deploy -g deploy /home/deploy/.ssh
touch /home/deploy/.ssh/authorized_keys
chown deploy:deploy /home/deploy/.ssh/authorized_keys
chmod 600 /home/deploy/.ssh/authorized_keys
if [[ "$kind" == private ]]; then
    install -m 0755 -o root -g root "$(dirname "$0")/hybrid-firewall" /usr/local/sbin/hybrid-firewall
    echo "deploy ALL=(root) NOPASSWD: /usr/local/sbin/hybrid-firewall" > /etc/sudoers.d/hybrid-firewall
    chmod 440 /etc/sudoers.d/hybrid-firewall
    visudo -cf /etc/sudoers.d/hybrid-firewall
    ufw allow from "$controller_ip" to any port 22 proto tcp comment 'controller ssh'
    ufw default deny incoming
    ufw default allow outgoing
    echo "Before enabling UFW, verify your existing administrator SSH access is allowed. From VM console: sudo ufw --force enable"
else
    echo "Azure: use the dedicated NIC NSG. Verify its SSH rule and host firewall settings. This script does not disable any firewall."
fi
if [[ "$runtime" == k3s ]]; then
    echo "Install single-node K3s separately per README, then allow deploy to run k3s (root-equivalent lab privilege)."
fi
echo "Add both controller public keys to /home/deploy/.ssh/authorized_keys and verify SSH from the controller."
