#!/usr/bin/env bash
# Run ONLY on a dedicated Ubuntu 24.04 controller VM.
set -euo pipefail
sudo apt-get update
sudo apt-get install -y fontconfig openjdk-21-jre docker.io openssh-server openssh-client git python3 python3-venv curl ca-certificates
sudo install -d -m 755 /etc/apt/keyrings
curl -fsSL https://pkg.jenkins.io/debian-stable/jenkins.io-2026.key | sudo tee /etc/apt/keyrings/jenkins-keyring.asc >/dev/null
echo 'deb [signed-by=/etc/apt/keyrings/jenkins-keyring.asc] https://pkg.jenkins.io/debian-stable binary/' | sudo tee /etc/apt/sources.list.d/jenkins.list >/dev/null
sudo apt-get update
sudo apt-get install -y jenkins
sudo systemctl enable --now docker ssh
sudo usermod -aG docker jenkins
sudo mkdir -p /etc/systemd/system/jenkins.service.d
printf '[Service]\nEnvironment="JENKINS_LISTEN_ADDRESS=127.0.0.1"\n' | sudo tee /etc/systemd/system/jenkins.service.d/listen.conf >/dev/null
sudo systemctl daemon-reload
sudo systemctl enable --now jenkins
sudo systemctl restart jenkins
echo "Jenkins: verify listener with sudo ss -ltnp, then use SSH tunnel on port 8080. Initial password: sudo cat /var/lib/jenkins/secrets/initialAdminPassword"
