#!/usr/bin/env python3
import base64, json, os, re, shlex, subprocess, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from portal.core import target_config

def requested():
    d=json.loads(base64.urlsafe_b64decode(os.environ["PAYLOAD"]))
    ids=d["targets"]
    if not isinstance(ids,list) or not ids or len(ids)>20 or len(set(ids))!=len(ids): raise ValueError("Invalid target selection")
    ts={t["id"]:t for t in target_config(os.getenv("HC_JENKINS_CONFIG","/etc/hybrid-cloud/targets.json"))}
    if any(i not in ts for i in ids): raise ValueError("Unknown target")
    return [ts[i] for i in ids]
def sshargs(t):
    return ["ssh","-o","BatchMode=yes","-o","StrictHostKeyChecking=yes","-o","ConnectTimeout=10","-o","ServerAliveInterval=15","-o","ServerAliveCountMax=3","-i",os.getenv("HC_JENKINS_SSH_KEY",str(Path.home()/".ssh/hybrid_deploy")),f'{t["user"]}@{t["host"]}']
def run():
    ts=requested()
    print("Validated targets:",", ".join(t["id"] for t in ts),flush=True)
    if sys.argv[1]=="validate": return
    if sys.argv[1]!="deploy": raise ValueError("Unknown command")
    build=os.environ["BUILD_NUMBER"]
    if not re.fullmatch(r"[0-9]+",build): raise ValueError("Invalid build number")
    image="hybrid-lab:build-"+build
    failed=[]
    for t in ts:
        print(f"\n=== {t['name']} ({t['id']}, {t['runtime']}) ===",flush=True)
        try:
            args=sshargs(t)
            remote=["docker","load"] if t["runtime"]=="docker" else ["sudo","-n","k3s","ctr","images","import","-"]
            with subprocess.Popen(["docker","save",image],stdout=subprocess.PIPE) as src:
                try:
                    with subprocess.Popen(args+[shlex.join(remote)],stdin=src.stdout) as dst:
                        src.stdout.close()
                        dst_rc=dst.wait()
                finally: src_rc=src.wait()
                if src_rc or dst_rc: raise RuntimeError("Image transfer failed")
            remote=["bash","-s","--",t["runtime"],image,build]
            subprocess.run(args+[shlex.join(remote)],input=Path("scripts/deploy-target.sh").read_bytes(),check=True)
            print("Verified HTTP /health on "+t["id"],flush=True)
        except Exception as ex:
            print("Target failed: "+t["id"]+": "+str(ex),flush=True)
            failed.append(t["id"])
    if failed: raise SystemExit("Deployment failed on: "+", ".join(failed)+". Other targets may already be deployed.")
if __name__=="__main__": run()
