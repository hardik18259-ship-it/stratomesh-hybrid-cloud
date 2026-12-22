# CloudBridge: live setup and demonstration

**Target project:** hybrid-cloud application deployment with a local VirtualBox private cloud and Microsoft Azure public cloud, Jenkins CI/CD, editable firewall rules, Docker and optional K3s.

## 0. Before starting

You need:
- Laptop with VirtualBox installed; hardware virtualization enabled. 16 GB RAM is comfortable; 8 GB can work with smaller Ubuntu Server VMs and Docker-only runtime, but Jenkins and Docker builds may be slow.
- Two Ubuntu Server 24.04 LTS ISO-created VMs in VirtualBox (controller + local target). Use Ubuntu Server, not Desktop, to save RAM.
- Azure subscription with permission to create a VM, public IP, and NSG; and manage the dedicated NSG. A student subscription is fine if eligible and the quota permits it.
- Network access on controller/targets for OS, Jenkins and Docker dependencies.
- A trusted Git repository containing this project. GitHub is permitted as source control; do **not** create GitHub Actions workflows.
- Use x86-64 controller and target VMs for the bundled Docker image build (the pipeline does not perform cross-architecture builds).

This is a lab, not production. Never connect corporate systems or use production credentials. Azure VMs, IPs, disks and other resources may cost money. Check your subscription's quota and estimated charges; stop/deallocate/delete lab resources when done. See [Azure VM quickstart](https://learn.microsoft.com/azure/virtual-machines/linux/quick-create-portal).

## 1. Architecture

```
Laptop browser
  │ SSH port forwarding: 8000 + 8080
  ▼
VirtualBox controller Ubuntu VM (NAT + host-only)
  ├─ FastAPI / SQLite dashboard (localhost:8000)
  ├─ Jenkins (localhost:8080) → build, test, package, deploy
  ├── SSH ──► VirtualBox target VM(s): Docker/K3s :8081, UFW
  └── SSH ──► Azure Ubuntu VM: Docker/K3s :8081, Azure NSG
                  ▲
                  └── WireGuard optional/recommended internal link ── local target
```

The controller manages deployments while the local target and Azure VM are the two workload environments. You can add targets hosted on another hypervisor too, as long as their SSH addresses are reachable.

## 2. Create local VirtualBox VMs

In VirtualBox, create two Ubuntu Server VMs.

| VM | RAM (suggested) | CPU | Disk | Role |
|---|---:|---:|---:|---|
| controller | 4 GB | 2 | 30 GB | Jenkins + portal |
| private-vm-1 | 2 GB | 2 | 15 GB | Local workload |
| private-vm-2 (optional) | 2 GB | 2 | 15 GB | Extra local workload |

Each VM gets **Adapter 1: NAT** (outbound Internet) and **Adapter 2: Host-only Adapter / Network** (laptop and VM connectivity). Create a host-only network in VirtualBox's network settings if necessary. Enable the second adapter and select that network on both. Ensure they boot, obtain addresses on the host-only network, and can reach each other. If DHCP is unavailable, configure unique static addresses on the host-only interface in Ubuntu Netplan; do not replace the NAT default route.

Install OpenSSH Server during Ubuntu setup or with:
```bash
sudo apt update
sudo apt install -y openssh-server
sudo systemctl enable --now ssh
ip -br -4 address
```

Example host-only addresses (replace with actual):
- laptop host-only adapter: 192.168.56.1
- controller: 192.168.56.101
- local target: 192.168.56.102
- second local target: 192.168.56.103

From the laptop, SSH to the controller using the username you created:
```bash
ssh STUDENT_USER@192.168.56.101
```
Confirm the fingerprint via the controller console. Check controller -> local target connectivity. Record actual IPs; the examples are not guaranteed.

Copy this project to the controller, for example with SCP from the laptop or Git clone. All remaining commands marked "controller" run inside that VM.

## 3. Azure VM (public cloud)

In [Azure portal](https://portal.azure.com):
1. Create a new resource group specifically for the lab, e.g. `hybrid-lab-rg`.
2. Create a Linux virtual machine. Select Ubuntu Server 24.04 LTS x64 (22.04 also works for the target), an available low-cost VM size with ~2 GB RAM or more, and SSH public key authentication. Choose a dedicated virtual network/subnet/NIC/NSG to avoid affecting other resources.
3. Set administrator username `azureuser` or your chosen value. Secure the SSH private key; do not commit or paste it into the portal.
4. Enable a public IPv4 address and a dedicated NIC NSG, e.g. `hybrid-lab-nsg`. Restrict inbound TCP 22 to the controller's public egress IP as a /32 (the laptop router/VPN may determine this). Do not add public SSH from all addresses. Do not open port 8081 yet; the dashboard will manage it later. Ensure there is no other broad overlapping allow rule and no subnet NSG blocking intended traffic. The Azure portal may give NSG/NIC different generated names; use the actual NSG and association.
5. Record subscription ID, resource group, exact NSG name and VM public IP. Verify you can SSH from the controller with the Azure-provided SSH key:
```bash
ssh -i ~/.ssh/AZURE_ADMIN_KEY azureuser@AZURE_PUBLIC_IP
```
If needed, copy the admin key securely from the laptop to controller and chmod 600. Do not commit keys. If SSH fails, first check VM power state, public IP, NSG and source public IP.

Note: Azure's NSG filters the public VM traffic. An additional host firewall on the VM would also need to allow intended traffic. Do not disable existing security policies; use a dedicated fresh lab VM. [NSG rule CLI reference](https://learn.microsoft.com/cli/azure/network/nsg/rule).

## 4. Install Jenkins and portal on the controller

On controller, in extracted project directory:
```bash
chmod +x scripts/*.sh
./scripts/install-controller.sh
sudo ss -ltnp
```
This installs Java 21, Docker, git, Jenkins LTS and Python. Verify Jenkins listens only on 127.0.0.1:8080. If it listens on all interfaces, adjust the systemd Jenkins HTTP listen configuration following the [official Linux install docs](https://www.jenkins.io/doc/book/installing/linux/) and do not expose it publicly. The script adds Jenkins to the docker group. This is root-equivalent lab privilege; never use it for untrusted builds.

Create an SSH tunnel from your laptop to controller. Keep the terminal open:
```bash
ssh -N -L 8000:127.0.0.1:8000 -L 8080:127.0.0.1:8080 STUDENT_USER@CONTROLLER_HOST_ONLY_IP
```

Open http://127.0.0.1:8080 on laptop.
- Retrieve initial Jenkins password on controller: `sudo cat /var/lib/jenkins/secrets/initialAdminPassword`.
- Unlock Jenkins, install suggested plugins (including Git and Pipeline), create a real admin user. Keep security/CSRF enabled.
- Verify Docker is accessible to Jenkins: `sudo -u jenkins -H docker info`.
- In Jenkins, open your user profile → Security → API Token → generate a token. Store the token only in the controller's protected .env file.

Create the portal Python environment:
```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Install Azure CLI on the controller using the [official installation guide](https://learn.microsoft.com/cli/azure/install-azure-cli#install-on-linux). Then, as the same normal controller user who will start the portal:
```bash
az login --use-device-code
az account set --subscription YOUR_SUBSCRIPTION_ID
az network nsg rule list --resource-group YOUR_RESOURCE_GROUP --nsg-name YOUR_NSG -o table
```
You need read and write permissions on the dedicated NSG (e.g. an appropriately scoped Network Contributor role assigned by the Azure subscription administrator). Do not grant broader permissions solely for this project. Azure CLI authentication is local to the portal user. Do not run the portal as root or copy credentials into the source repository.

## 5. Generate controller SSH keys

On the controller:
```bash
mkdir -p ~/.ssh
chmod 700 ~/.ssh
ssh-keygen -t ed25519 -f ~/.ssh/hybrid_portal -C hybrid-portal
sudo -u jenkins -H mkdir -p /var/lib/jenkins/.ssh
sudo -u jenkins -H chmod 700 /var/lib/jenkins/.ssh
sudo -u jenkins -H ssh-keygen -t ed25519 -f /var/lib/jenkins/.ssh/hybrid_deploy -C hybrid-jenkins
cat ~/.ssh/hybrid_portal.pub
sudo cat /var/lib/jenkins/.ssh/hybrid_deploy.pub
```

For automatic lab access, use separate dedicated keys with empty passphrase only on the isolated controller and keep their mode 0600 and ownership correct. Do not disclose the private keys. Copy **public keys only** to each target's `/home/deploy/.ssh/authorized_keys` as described below.

## 6. Prepare each deployment target

Copy the two scripts `scripts/setup-target.sh` and `scripts/hybrid-firewall` from the project to each target, to the same directory (for example SCP using your normal administrator SSH account). On each local target:
```bash
sudo bash setup-target.sh private docker CONTROLLER_HOST_ONLY_IP/32
```

On the Azure target:
```bash
sudo bash setup-target.sh public docker CONTROLLER_PUBLIC_EGRESS_IP/32
```
These scripts prepare a dedicated deploy user, Docker, SSH and the UFW helper for local targets. The deploy user has Docker access (root-equivalent lab privilege).

On EACH TARGET, append the two controller public key lines:
```bash
sudoedit /home/deploy/.ssh/authorized_keys
sudo chown deploy:deploy /home/deploy/.ssh/authorized_keys
sudo chmod 600 /home/deploy/.ssh/authorized_keys
```
On local target **from its VirtualBox console**, make sure all needed administrative SSH access rules exist before enabling UFW:
```bash
sudo ufw status verbose
sudo ufw allow from LAPTOP_HOST_ONLY_IP/32 to any port 22 proto tcp
sudo ufw --force enable
sudo ufw status numbered
```
The controller SSH allow was created by the setup script. Do not add an unmanaged port 8081 rule if you intend to demonstrate opening it through the dashboard. The Azure VM's existing host firewall policy must not block port 8081 if the NSG allows it. The public setup script does not change/disable host firewalls.

On the target console, obtain actual SSH host public-key fingerprint:
```bash
sudo ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
```
Then **from controller**, for each target, run both commands and confirm the fingerprint matches before accepting:
```bash
ssh -i ~/.ssh/hybrid_portal deploy@TARGET_IP true
sudo -u jenkins -H ssh -i /var/lib/jenkins/.ssh/hybrid_deploy deploy@TARGET_IP docker version
```
Verify on private target:
```bash
ssh -i ~/.ssh/hybrid_portal deploy@LOCAL_TARGET_IP 'sudo -n /usr/local/sbin/hybrid-firewall list'
```
Never use `StrictHostKeyChecking=no` to bypass verification.

### Optional K3s (single-node Kubernetes)

Docker alone meets the allowed tooling requirement; K3s can be shown on one target to demonstrate Kubernetes. K3s is installed on **that target** only, not on the laptop. Use a dedicated test VM with adequate resources.
- Follow [K3s quick-start](https://docs.k3s.io/quick-start); use official installer, inspect scripts before executing. Install a single-node server, without bundled Traefik or ServiceLB:
```bash
curl -fsSL https://get.k3s.io -o /tmp/k3s-install.sh
# inspect /tmp/k3s-install.sh, then:
sudo sh /tmp/k3s-install.sh server --disable traefik --disable servicelb
sudo k3s kubectl get nodes
```
- For the lab only, allow deploy to use K3s as root (root-equivalent):
```bash
echo 'deploy ALL=(root) NOPASSWD: /usr/local/bin/k3s' | sudo tee /etc/sudoers.d/hybrid-k3s
sudo chmod 440 /etc/sudoers.d/hybrid-k3s
sudo visudo -cf /etc/sudoers.d/hybrid-k3s
```
Confirm `command -v k3s` is /usr/local/bin/k3s; adjust sudoers path if not.
- Do not open Kubernetes API or cluster ports to the Internet. Check host firewall compatibility per K3s networking requirements and verify node Ready before deployment. This project uses a single host-network pod and readiness probe; it does not configure a cross-cloud Kubernetes cluster.
- Set that target's `runtime` to `k3s` in the next step. Use a fresh target, or stop/remove the earlier Docker sample first: `docker rm -f hybrid-sample`. To switch back to Docker, remove the K3s deployment first: `sudo k3s kubectl delete deployment hybrid-sample`. Do not run both on port 8081.

## 7. Register targets on controller

```bash
sudo mkdir -p /etc/hybrid-cloud
sudo cp config/targets.example.json /etc/hybrid-cloud/targets.json
sudoedit /etc/hybrid-cloud/targets.json
sudo chmod 644 /etc/hybrid-cloud/targets.json
```

Edit every example value to match your actual setup:
- Keep local-1 + azure-1; remove local-2 unless it exists.
- `host`: reachable SSH IP/DNS address (IPv4 or hostname).
- `app_host`: address used to open the app from your browser.
- `user`: deploy account created on target.
- `runtime`: docker or k3s.
- `subscription`, `resource_group`, `nsg`: correct Azure values for the public target.
- `type`: private or public; `platform`: display name (VirtualBox, Azure VM, Proxmox etc.).
- Add more private targets with unique IDs and reachable SSH addresses. One controller config file is read by portal and Jenkins; restart portal after edits. No keys or tokens belong in this JSON.

Confirm Jenkins can read it: `sudo -u jenkins -H cat /etc/hybrid-cloud/targets.json`.
The project trusts administrator-maintained registry content. Targets must be VMs you are authorized to manage.

## 8. Create the Jenkins pipeline

1. Create a new Git repository (on GitHub or your own Git server). Commit the extracted project excluding .env, data, target config and secrets. Push to the repo. No GitHub Actions.
2. In Jenkins click **New Item**, name **hybrid-deploy**, select **Pipeline**, click OK.
3. In Pipeline section, choose **Pipeline script from SCM**. SCM: Git; enter your trusted repository clone URL; add read-only Git credentials in Jenkins if private; specify correct branch (e.g. */main); script path `Jenkinsfile`. Save.
4. Click Build Now once to initialize the Jenkinsfile's parameter. This initial run may fail because no portal PAYLOAD was supplied; no workload deploys. Afterward verify "Build with Parameters" appears with PAYLOAD.
5. Check Jenkins has one available executor and the local Git repo clone works. Use only trusted source code; Jenkins runs builds with powerful permissions.

The portal calls Jenkins' authenticated remote API with an API token, captures the queue ID and polls the resulting build. See [Jenkins remote API](https://www.jenkins.io/doc/book/using/remote-access-api/).

## 9. Start real portal

On controller:
```bash
cp .env.example .env
chmod 600 .env
nano .env
```
Set:
- HC_MODE=live
- HC_PORTAL_USER and a long unique password (generate e.g. `openssl rand -hex 24`)
- HC_CONFIG=/etc/hybrid-cloud/targets.json
- HC_SSH_KEY, HC_KNOWN_HOSTS (portal user's key and verified known_hosts)
- HC_JENKINS_URL=http://127.0.0.1:8080
- HC_JENKINS_JOB=hybrid-deploy
- HC_JENKINS_USER, HC_JENKINS_TOKEN (from Jenkins)

Then (from project directory):
```bash
source .env
.venv/bin/python -m uvicorn portal.app:app --host 127.0.0.1 --port 8000 --workers 1
```
Leave process and laptop SSH tunnel running. Open http://127.0.0.1:8000 on laptop. Browser prompts for the portal username/password. The sidebar should say **Live mode**, not Simulation. Portal and Jenkins remain reachable only through the SSH tunnel. Do not bind this classroom console to a public interface.

## 10. Recommended: demonstrate a real private–public network link

A hybrid architecture is stronger when the on-premise and cloud environments exchange traffic directly, rather than merely receiving the same image. Set up **WireGuard** between local workload VM and Azure VM. The local VM initiates connection through NAT; no laptop router port forwarding is needed. This is optional for running the portal but recommended for the hybrid-cloud viva.

On EACH target, as administrator:
```bash
sudo apt install -y wireguard
sudo install -d -m 700 /etc/wireguard
sudo sh -c 'umask 077; wg genkey > /etc/wireguard/private.key; wg pubkey < /etc/wireguard/private.key > /etc/wireguard/public.key'
sudo cat /etc/wireguard/public.key
```
Exchange only public keys. Create `/etc/wireguard/wg0.conf` with mode 0600 via sudoedit. Use the locally generated private key value on its own host, never elsewhere. On Azure:
```ini
[Interface]
Address = 10.77.0.2/24
ListenPort = 51820
PrivateKey = AZURE_PRIVATE_KEY_VALUE

[Peer]
PublicKey = LOCAL_PUBLIC_KEY_VALUE
AllowedIPs = 10.77.0.1/32
```
On local target:
```ini
[Interface]
Address = 10.77.0.1/24
PrivateKey = LOCAL_PRIVATE_KEY_VALUE

[Peer]
PublicKey = AZURE_PUBLIC_KEY_VALUE
AllowedIPs = 10.77.0.2/32
Endpoint = AZURE_PUBLIC_IP:51820
PersistentKeepalive = 25
```
In Azure portal NSG, **manually** add inbound UDP 51820 from the local Internet egress IPv4 /32; this management port is intentionally protected in the dashboard. If the local UFW policies need adjustments for the handshake, make only necessary targeted changes. Start both:
```bash
sudo chmod 600 /etc/wireguard/wg0.conf
sudo systemctl enable --now wg-quick@wg0
sudo wg show
```
From local: `ping -c 3 10.77.0.2`. From Azure: `ping -c 3 10.77.0.1`. Confirm latest handshake and transfer counters.
Once deployed, use dashboard private firewall rules to allow TCP 8081 specifically from 10.77.0.2/32. From Azure: `curl http://10.77.0.1:8081/health`. This shows a real cross-environment application request. The Azure NSG governs outer/public network traffic (including WireGuard UDP); it does not independently inspect application TCP packets inside encrypted WireGuard. Leave public application access controlled by NSG and use target host firewall rules if filtering tunnel traffic is required. No routing/forwarding of arbitrary subnets is configured.

## 11. What to demonstrate for the project

1. **Infrastructure:** two configured hosts, click Check connection on each. Explain local VM vs Azure VM.
2. **Firewall:** choose local target; add TCP 8081 allow sourced from laptop host-only IP /32. Choose Azure VM; add TCP 8081 allow sourced from laptop public egress IP /32. Firewall page re-reads managed platform rules after changes. Use narrow CIDRs for demo.
3. **Private deployment:** select Private and VirtualBox target. Start. Open logs, wait for successful Jenkins build, then visit http://LOCAL_TARGET_IP:8081/health from laptop. Confirm JSON version matches Jenkins build.
4. **Public deployment:** select Public and Azure VM. Open http://AZURE_PUBLIC_IP:8081/health after successful Jenkins deployment and rule creation.
5. **Hybrid deployment:** select Hybrid and both targets. Show same Jenkins build and health version on both. Optionally choose second local VM too.
6. **Security proof:** edit the portal-created firewall rule to a different allowed source; test from a fresh connection, then change back. Delete rule and confirm a *new* connection is denied (existing established sessions can remain alive temporarily). A different unmanaged rule may still allow access; inspect the actual NSG/UFW if traffic remains open. Avoid SSH rule changes.
7. **Network proof:** show WireGuard handshake and Azure -> local app curl from Step 10. Explain that the management plane is centralized and workloads run in both environments.
8. **Optional Kubernetes:** show `sudo k3s kubectl get pods -o wide` on K3s target and dashboard deployment logs.
9. **CI failure demonstration:** modify a unit test to intentionally fail in a separate trusted Git branch, point Jenkins at that branch and run. Jenkins should stop before deploy. Restore branch/test afterward.
10. Show deployment history and build logs in portal, Jenkins build status, target app browser output, UFW status and Azure NSG rules. Those are stronger evidence than simulated screenshots.

## Troubleshooting

| Symptom | Check |
|---|---|
| Portal opens in Simulation | Source .env and verify HC_MODE=live. |
| SSH connectivity fails | NAT outbound, host-only reachability, exact IP, key ownership, fingerprint, NSG/user, deploy authorized_keys. |
| Jenkins submission uncertain | Inspect Jenkins queue and builds before retrying; token/user/job path and initialization. |
| Jenkins says Docker permission denied | `sudo -u jenkins -H docker info`; restart Jenkins after group change. |
| Pipeline says unknown target | Controller registry /etc/hybrid-cloud/targets.json and portal HC_CONFIG must match. |
| Build succeeds but app browser inaccessible | Check app on target with `curl http://127.0.0.1:8081/health`; then UFW/NSG, source CIDR, VPN, routing and Azure IP. |
| Private firewall reports inactive | Enable UFW from target console after ensuring SSH access. |
| Azure CLI authorization error | On controller as portal user, `az account show`; verify correct subscription and NSG-scoped role/reauthentication. |
| K3s pod Pending or image unavailable | Node Ready, `sudo k3s ctr images ls`, `sudo k3s kubectl describe pod ...`, correct same CPU architecture, port 8081 free. |
| Deployment fails midway | Review per-target log. Successful targets may already be on new build; fix failed target and rerun. |
| Portal firewall reports change failed | Refresh actual managed rules and inspect UFW/NSG before retrying. Do not assume rollback succeeded. |

## Cleanup

Stop the portal and SSH tunnel. Delete portal-owned inbound rules you no longer need. For Docker sample: `docker rm -f hybrid-sample`; K3s sample: `sudo k3s kubectl delete deployment hybrid-sample`. Stop/deallocate the Azure VM between demos; deleting the student-only resource group removes its resources (verify it contains nothing else first). Unneeded Azure disks and IP resources can continue generating charges. Shut down VirtualBox VMs. Revoke Jenkins API token and remove lab SSH and WireGuard keys after the class.

## Testing locally

```bash
.venv/bin/pip install httpx
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m unittest discover -s sample -v
```
The included browser smoke test requires a Chromium executable and Playwright; start the demo server on 8765 and run `python tests/browser_smoke.py` from the project. It modifies only the demo database. Use a fresh disposable demo database to avoid duplicate fixture rules.

Live acceptance is required on the actual laptop and Azure subscription; mocked adapters and simulation cannot validate real remote hosts.
