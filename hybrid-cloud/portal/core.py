import base64, ipaddress, json, os, re, shlex, subprocess, urllib.parse, urllib.request
from pathlib import Path
from uuid import uuid4

ID = re.compile(r"^[a-z][a-z0-9-]{0,39}$")
HOST = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.-]{0,252}$")
USER = re.compile(r"^[a-z_][a-z0-9_-]{0,31}$")
RULE = re.compile(r"^hc-[0-9a-f]{32}$")
PROTECTED = {22, 8000, 8080, 6443, 10250, 51820}
APP_PORT = 8081

def target_config(path):
    rows = json.loads(Path(path).read_text())
    if not isinstance(rows, list) or not rows: raise ValueError("Configure at least one target")
    ids=set()
    for t in rows:
        if not ID.fullmatch(t["id"]) or t["id"] in ids: raise ValueError("Invalid or duplicate target ID")
        ids.add(t["id"])
        if t["type"] not in {"public","private"} or t["runtime"] not in {"docker","k3s"}: raise ValueError("Invalid target type/runtime")
        if not all(HOST.fullmatch(t[k]) for k in ("host","app_host")) or not USER.fullmatch(t["user"]): raise ValueError("Invalid SSH host/user")
        if t["type"]=="public" and not all(t.get(k) for k in ("subscription","resource_group","nsg")): raise ValueError("Azure target needs subscription, resource_group and nsg")
    return rows

def validate_rule(port, protocol, source):
    if not isinstance(port,int) or isinstance(port,bool) or not 1 <= port <= 65535 or port in PROTECTED:
        raise ValueError("Choose port 1–65535, excluding protected management ports")
    if protocol not in ("tcp","udp"): raise ValueError("Protocol must be TCP or UDP")
    try:
        net=ipaddress.IPv4Network(source,strict=False)
    except ValueError: raise ValueError("Enter a valid IPv4 address or CIDR")
    return dict(port=port,protocol=protocol,source=str(net))

def select_targets(targets, mode, ids):
    if mode not in ("private","public","hybrid") or not ids or len(ids)!=len(set(ids)): raise ValueError("Select a valid deployment type and unique targets")
    lookup={t["id"]:t for t in targets}
    if any(i not in lookup for i in ids): raise ValueError("Unknown target")
    selected=[lookup[i] for i in ids]
    needed={"private","public"} if mode=="hybrid" else {mode}
    if {t["type"] for t in selected}!=needed: raise ValueError("Selected targets must match the deployment type")
    return selected

def checked(args, timeout=45):
    try:
        p=subprocess.run(args, capture_output=True, text=True, timeout=timeout)
    except (OSError,subprocess.TimeoutExpired) as e: raise RuntimeError(f"Command unavailable or timed out: {type(e).__name__}") from e
    if p.returncode: raise RuntimeError((p.stderr or p.stdout or "Command failed")[-1500:].strip())
    return p.stdout

def ssh(t, args):
    return checked(["ssh","-o","BatchMode=yes","-o","StrictHostKeyChecking=yes","-o","ConnectTimeout=8",
        "-o","UserKnownHostsFile="+os.environ["HC_KNOWN_HOSTS"],"-i",os.environ["HC_SSH_KEY"],f'{t["user"]}@{t["host"]}',shlex.join(args)],60)
def az(t, args):
    return checked(["az","network","nsg","rule",*args,"--subscription",t["subscription"],"--resource-group",t["resource_group"],"--nsg-name",t["nsg"],"--only-show-errors","-o","json"],90)
def azure_all(t):
    return json.loads(az(t,["list"]))
def list_rules(t):
    if t["type"]=="private":
        return json.loads(ssh(t,["sudo","-n","/usr/local/sbin/hybrid-firewall","list"]))
    out=[]
    for r in azure_all(t):
        if not RULE.fullmatch(r["name"]) or r.get("description")!="Managed by Hybrid Cloud Portal" or r.get("direction")!="Inbound" or r.get("access")!="Allow": continue
        port=r.get("destinationPortRange") or (r.get("destinationPortRanges") or [""])[0]
        source=r.get("sourceAddressPrefix") or (r.get("sourceAddressPrefixes") or [""])[0]
        try: normalized=validate_rule(int(port),r["protocol"].lower(),source)
        except (ValueError,TypeError): continue
        out.append({"id":r["name"],**normalized})
    return out

def change_rule(t, verb, rid, rule=None):
    if not RULE.fullmatch(rid): raise ValueError("Invalid rule ID")
    if t["type"]=="private":
        args=["sudo","-n","/usr/local/sbin/hybrid-firewall",verb,rid]
        if rule: args += [str(rule["port"]),rule["protocol"],rule["source"]]
        ssh(t,args)
    else:
        existing={r["id"]:r for r in list_rules(t)}
        if verb in ("update","delete") and rid not in existing: raise ValueError("Managed rule not found")
        if verb=="delete":
            az(t,["delete","--name",rid])
        else:
            args=["create" if verb=="add" else "update","--name",rid,"--access","Allow","--direction","Inbound","--protocol",rule["protocol"].capitalize(),"--source-address-prefixes",rule["source"],"--source-port-ranges","*","--destination-address-prefixes","*","--destination-port-ranges",str(rule["port"]),"--description","Managed by Hybrid Cloud Portal"]
            if verb=="add":
                occupied={r["priority"] for r in azure_all(t)}
                priority=next((i for i in range(200,4097) if i not in occupied),None)
                if priority is None: raise ValueError("NSG has no free rule priority")
                args+=["--priority",str(priority)]
            az(t,args)
    current={r["id"]:r for r in list_rules(t)}
    if verb=="delete":
        if rid in current: raise RuntimeError("Rule deletion could not be verified")
    elif current.get(rid)!={"id":rid,**rule}: raise RuntimeError("Firewall change could not be verified; refresh rules")

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None

class Jenkins:
    def __init__(self):
        self.url=os.environ["HC_JENKINS_URL"].rstrip("/")
        self.job="/job/"+urllib.parse.quote(os.environ["HC_JENKINS_JOB"],safe="")
        self.auth="Basic "+base64.b64encode((os.environ["HC_JENKINS_USER"]+":"+os.environ["HC_JENKINS_TOKEN"]).encode()).decode()
    def request(self,path,data=None):
        req=urllib.request.Request(self.url+path,data=urllib.parse.urlencode(data).encode() if data is not None else None,headers={"Authorization":self.auth})
        try:
            with urllib.request.build_opener(NoRedirect()).open(req,timeout=12) as res:
                return res.headers,res.read(524288)
        except Exception as e: raise RuntimeError("Jenkins request failed: "+str(e)) from e
    def json(self,path): return json.loads(self.request(path)[1])
    def start(self,payload):
        encoded=base64.urlsafe_b64encode(json.dumps(payload).encode()).decode()
        h,_=self.request(self.job+"/buildWithParameters",{"PAYLOAD":encoded})
        m=re.search(r"/queue/item/(\d+)/?",h.get("Location",""))
        if not m: raise RuntimeError("Jenkins accepted a request but returned no queue ID. Inspect Jenkins before retrying.")
        return int(m.group(1))
    def queue(self,n): return self.json(f"/queue/item/{n}/api/json")
    def build(self,n): return self.json(f"{self.job}/{n}/api/json")
    def recover_build(self,queue_id):
        builds=self.json(self.job+"/api/json?tree=builds[number,queueId]")["builds"]
        return next((b["number"] for b in builds if b.get("queueId")==queue_id),None)
    def logs(self,n): 
        b=self.request(f"{self.job}/{n}/consoleText")[1]
        return b.decode(errors="replace")+("\n[output truncated at 512 KiB]" if len(b)==524288 else "")
