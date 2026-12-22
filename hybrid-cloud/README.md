# CloudBridge — Hybrid Cloud Deployment Platform

A student laboratory project using **VirtualBox**, **Microsoft Azure VM**, **Jenkins**, Docker, optional single-node K3s, UFW and Azure Network Security Groups. No AWS account, GitHub Actions, Firebase or Vercel.

## What is included

- Responsive cloud management dashboard with overview, infrastructure, deployments and firewall pages.
- Private, public and hybrid deployment modes; select one or more pre-registered Linux VMs.
- Real Jenkins REST API integration: queue a trusted pipeline, retrieve queue/build status and console logs.
- Docker image build, unit tests, SSH image transfer and per-target HTTP health verification.
- Docker runtime, or optional single-node Kubernetes (K3s) runtime per target.
- Actual IPv4 inbound firewall rule create/read/update/delete through UFW and Azure NSG adapters. Only portal-created rules are managed. SSH and infrastructure management ports are protected.
- SQLite deployment history. No cloud credentials stored in the database.
- Explicit **simulation mode** for demonstrating the UI without infrastructure. It never runs external infrastructure commands.

Read **SETUP.md** before using live mode. The setup is intentionally a single-user, trusted classroom lab, not an Internet-facing multi-tenant service.

## Architecture

![CloudBridge architecture](docs/architecture.png)

A controller Ubuntu VM inside VirtualBox runs the portal and Jenkins. One or more other local Ubuntu VMs are the private deployment targets. The public target is an Azure Ubuntu VM. A common pipeline runs on the controller. SSH keys authorize image transfer and deployment; the optional/recommended WireGuard link demonstrates actual private-to-public network connectivity. The dashboard reaches local firewalls over SSH and uses Azure CLI for dedicated NSG rules.

## Start quickly (simulation)

Install Python 3.11+ and run these commands from the extracted project.

Linux/macOS:
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m uvicorn portal.app:app --host 127.0.0.1 --port 8000
```

Windows PowerShell:
```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn portal.app:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000. Simulated targets, pipeline messages and firewall rules are labelled as simulation. They do not prove deployment. For an assessed project, complete live setup.

## Files

| File | Purpose |
| --- | --- |
| SETUP.md | Full VirtualBox, Azure, Jenkins, networking and demo instructions |
| portal/ | FastAPI API, static frontend, Jenkins/SSH/Azure adapters |
| Jenkinsfile | Pipeline definition |
| ci/deploy.py | Validated target selection and image transfer |
| scripts/install-controller.sh | Ubuntu controller prerequisites and Jenkins |
| scripts/setup-target.sh | Dedicated deployment VM preparation |
| scripts/hybrid-firewall | Root-owned UFW rule helper |
| scripts/deploy-target.sh | Docker/K3s deployment and application health verification |
| sample/ | Sample web application, Dockerfile and tests |
| config/targets.example.json | Example SSH target registry |
| tests/ | API and adapter tests; optional browser smoke test |
| docs/architecture.png | Updated Azure architecture |
| TEST-RESULTS.txt | Test outcomes and limits |

## Deliberate boundaries

- An admin provisions Ubuntu VMs in VirtualBox and Azure before registering them in the JSON config. This is a workload deployment console, not a cloud account/VM provisioning service.
- The trusted Git repository is configured in Jenkins; the dashboard cannot run arbitrary repositories or shell commands. To deploy another application, adapt the repository's sample, tests and health endpoint first.
- Each registered VM hosts one example app on TCP 8081. Hybrid deployments can partially succeed: Jenkins marks failure if any selected target fails, and the console identifies failed targets. It is not a distributed atomic rollback system.
- Multiple hypervisors can be represented by Linux VMs on any reachable hypervisor; registration uses SSH, not hypervisor-management APIs.
- The live platform requires a valid Azure subscription, network access, real VMs, Jenkins and configured credentials. Simulation is not used automatically when live requests fail.
- Firewall lists show only portal-owned inbound rules, **not** a complete effective firewall audit. Other Azure subnet/NIC rules, UFW rules, and routing may affect actual reachability.
- Management/services are loopback-bound on the controller and accessed by an SSH tunnel. Docker-group and optional K3s administrator privileges are root-equivalent; use only dedicated isolated lab VMs and trusted source code.
