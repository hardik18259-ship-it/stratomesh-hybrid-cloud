import base64, hmac, json, os, sqlite3, time, threading
from pathlib import Path
from datetime import datetime, timezone
from uuid import uuid4
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from portal import core

DEMO=os.getenv("HC_MODE","demo")=="demo"
DB=Path(os.getenv("HC_DB","data/demo.sqlite3" if DEMO else "data/live.sqlite3"))
DB.parent.mkdir(parents=True,exist_ok=True)
LOCK=threading.RLock()
DEMO_TARGETS=[
 dict(id="local-1",name="VirtualBox Ubuntu 01",type="private",platform="VirtualBox",host="192.168.56.102",app_host="192.168.56.102",user="deploy",runtime="docker"),
 dict(id="local-2",name="VirtualBox Ubuntu 02",type="private",platform="VirtualBox",host="192.168.56.103",app_host="192.168.56.103",user="deploy",runtime="k3s"),
 dict(id="azure-1",name="Azure Ubuntu VM",type="public",platform="Azure VM",host="203.0.113.10",app_host="203.0.113.10",user="deploy",runtime="docker")]
TARGETS=DEMO_TARGETS if DEMO else core.target_config(os.environ["HC_CONFIG"])
if not DEMO:
    for required in ("HC_PORTAL_USER","HC_PORTAL_PASSWORD","HC_SSH_KEY","HC_KNOWN_HOSTS","HC_JENKINS_URL","HC_JENKINS_JOB","HC_JENKINS_USER","HC_JENKINS_TOKEN"):
        if not os.getenv(required) or "REPLACE_" in os.environ[required]: raise RuntimeError("Configure "+required)
app=FastAPI(title="Hybrid Cloud Portal",docs_url=None,redoc_url=None)
STATIC=Path(__file__).parent/"static"
app.mount("/static",StaticFiles(directory=STATIC),name="static")
def conn():
    c=sqlite3.connect(DB,timeout=20)
    c.row_factory=sqlite3.Row
    return c
with conn() as c:
    c.executescript("""CREATE TABLE IF NOT EXISTS deployments(id TEXT PRIMARY KEY, name TEXT, mode TEXT, targets TEXT, status TEXT, created REAL, queue INTEGER, build INTEGER, detail TEXT);
    CREATE TABLE IF NOT EXISTS demo_rules(id TEXT PRIMARY KEY,target TEXT,port INTEGER,protocol TEXT,source TEXT);
    CREATE TABLE IF NOT EXISTS checks(target TEXT PRIMARY KEY,status TEXT,checked REAL);""")
@app.middleware("http")
async def protect(request: Request, call_next):
    if not DEMO:
        expected="Basic "+base64.b64encode((os.environ["HC_PORTAL_USER"]+":"+os.environ["HC_PORTAL_PASSWORD"]).encode()).decode()
        if not hmac.compare_digest(request.headers.get("authorization",""),expected):
            return JSONResponse({"detail":"Authentication required"},401,headers={"WWW-Authenticate":'Basic realm="Hybrid Cloud"'})
    if request.method not in ("GET","HEAD","OPTIONS") and request.headers.get("x-portal-request")!="1":
        return JSONResponse({"detail":"Missing request protection header"},403)
    response=await call_next(request)
    response.headers["Cache-Control"]="no-store"
    response.headers["X-Content-Type-Options"]="nosniff"
    response.headers["X-Frame-Options"]="DENY"
    response.headers["Content-Security-Policy"]="default-src 'self'; style-src 'self'; script-src 'self'; connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'"
    return response

def fail(e):
    raise HTTPException(400 if isinstance(e,ValueError) else 502,str(e))
def target(tid):
    t=next((t for t in TARGETS if t["id"]==tid),None)
    if not t: raise HTTPException(404,"Target not found")
    return t
def record(row):
    x=dict(row); x["targets"]=json.loads(x["targets"])
    x["created_at"]=datetime.fromtimestamp(x["created"],timezone.utc).isoformat()
    return x
def sync(row):
    if row["status"] in ("SUCCESS","FAILURE","ABORTED","UNSTABLE","NOT_BUILT"): return row
    if DEMO:
        elapsed=time.time()-row["created"]
        row["status"]="SUCCESS" if elapsed>=10 else ("RUNNING" if elapsed>=2 else "QUEUED")
        row["detail"]="Simulated pipeline only"
    else:
        try:
            j=core.Jenkins()
            if not row["build"] and row["queue"]:
                try:
                    q=j.queue(row["queue"])
                    if q.get("cancelled"): row["status"]="ABORTED"
                    elif q.get("executable"): row["build"]=q["executable"]["number"]
                    else: row["status"]="QUEUED"; row["detail"]=q.get("why") or "Waiting for executor"
                except RuntimeError:
                    # Jenkins expires completed queue entries. Match the saved queue ID,
                    # never guess from the latest build or another user's deployment.
                    row["build"]=j.recover_build(row["queue"])
                    if not row["build"]: raise RuntimeError("Queue status unavailable; inspect Jenkins")
            if row["build"]:
                b=j.build(row["build"])
                row["status"]="RUNNING" if b["building"] else (b.get("result") or "UNKNOWN")
                row["detail"]="Jenkins build #"+str(row["build"])
        except Exception as e: row["status"]="UNKNOWN"; row["detail"]=str(e)
    with conn() as c: c.execute("UPDATE deployments SET status=?,build=?,detail=? WHERE id=?",(row["status"],row["build"],row["detail"],row["id"]))
    return row

@app.get("/")
def index(): return FileResponse(STATIC/"index.html")
@app.get("/api/overview")
def overview():
    with conn() as c:
        checks={r["target"]:dict(r) for r in c.execute("SELECT * FROM checks")}
        rows=[record(r) for r in c.execute("SELECT * FROM deployments ORDER BY created DESC LIMIT 50")]
    # Poll only the newest nonterminal builds; Jenkins requests are not made for completed builds.
    rows=[sync(r) if i<5 else r for i,r in enumerate(rows)]
    return {"demo":DEMO,"targets":[{k:t[k] for k in ("id","name","type","platform","host","app_host","runtime")} | {"check":checks.get(t["id"])} for t in TARGETS],"deployments":rows,"app_port":core.APP_PORT}
class Deployment(BaseModel):
    name:str=Field(min_length=1,max_length=60,pattern=r".*\S.*")
    mode:str
    targets:list[str]=Field(min_length=1,max_length=20)
@app.post("/api/deployments")
def deploy(d:Deployment):
    try: selected=core.select_targets(TARGETS,d.mode,d.targets)
    except ValueError as e: fail(e)
    did=str(uuid4()); now=time.time()
    # Insert before submitting so uncertain submission never appears successful.
    with conn() as c: c.execute("INSERT INTO deployments VALUES (?,?,?,?,?,?,?,?,?)",(did,d.name.strip(),d.mode,json.dumps(d.targets),"QUEUED",now,None,None,"Simulated pipeline only" if DEMO else "Submitting to Jenkins"))
    if not DEMO:
        try:
            q=core.Jenkins().start({"deployment":did,"targets":[t["id"] for t in selected]})
            with conn() as c: c.execute("UPDATE deployments SET queue=?,detail=? WHERE id=?",(q,"Queued in Jenkins",did))
        except Exception as e:
            with conn() as c: c.execute("UPDATE deployments SET status='UNKNOWN',detail=? WHERE id=?",(str(e),did))
            raise HTTPException(502,"Submission outcome uncertain; inspect Jenkins before retrying")
    return {"id":did}
@app.get("/api/deployments/{did}/logs")
def logs(did:str):
    with conn() as c: r=c.execute("SELECT * FROM deployments WHERE id=?",(did,)).fetchone()
    if not r: raise HTTPException(404,"Deployment not found")
    r=sync(record(r))
    if DEMO:
        lines=["[SIMULATION] Pipeline queued","[SIMULATION] Checked out sample application","[SIMULATION] Unit tests passed","[SIMULATION] Docker image packaged","[SIMULATION] Deployed to "+", ".join(r["targets"]),"[SIMULATION] Health check passed"]
        return {"text":"\n".join(lines[:max(1,min(6,int((time.time()-r["created"])/2)+1))]),"status":r["status"]}
    try: return {"text":core.Jenkins().logs(r["build"]) if r["build"] else r["detail"],"status":r["status"]}
    except Exception as e: fail(e)

@app.post("/api/targets/{tid}/check")
def check(tid:str):
    t=target(tid)
    try: 
        if not DEMO: core.ssh(t,["true"])
        status="Simulated reachable" if DEMO else "SSH reachable"
    except Exception as e: status="Unreachable: "+str(e)
    with conn() as c: c.execute("INSERT OR REPLACE INTO checks VALUES(?,?,?)",(tid,status,time.time()))
    return {"status":status}
class RuleInput(BaseModel):
    port:int=Field(strict=True)
    protocol:str
    source:str
@app.get("/api/targets/{tid}/rules")
def rules(tid:str):
    t=target(tid)
    try:
        if DEMO:
            with conn() as c: return [dict(r) for r in c.execute("SELECT id,port,protocol,source FROM demo_rules WHERE target=?",(tid,))]
        return core.list_rules(t)
    except Exception as e: fail(e)
def mutate(tid,verb,rid,rule=None):
    t=target(tid)
    try:
        if not core.RULE.fullmatch(rid): raise ValueError("Invalid rule ID")
        r=core.validate_rule(**rule.model_dump()) if rule else None
        with LOCK:
            if DEMO:
                with conn() as c:
                    if verb=="add": c.execute("INSERT INTO demo_rules VALUES(?,?,?,?,?)",(rid,tid,r["port"],r["protocol"],r["source"]))
                    else:
                        if not c.execute("SELECT 1 FROM demo_rules WHERE id=? AND target=?",(rid,tid)).fetchone(): raise ValueError("Rule not found")
                        if verb=="update": c.execute("UPDATE demo_rules SET port=?,protocol=?,source=? WHERE id=? AND target=?",(r["port"],r["protocol"],r["source"],rid,tid))
                        else: c.execute("DELETE FROM demo_rules WHERE id=? AND target=?",(rid,tid))
            else: core.change_rule(t,verb,rid,r)
        return {"id":rid}
    except Exception as e: fail(e)
@app.post("/api/targets/{tid}/rules")
def add(tid:str,rule:RuleInput): return mutate(tid,"add","hc-"+uuid4().hex,rule)
@app.put("/api/targets/{tid}/rules/{rid}")
def update(tid:str,rid:str,rule:RuleInput): return mutate(tid,"update",rid,rule)
@app.delete("/api/targets/{tid}/rules/{rid}")
def delete(tid:str,rid:str): return mutate(tid,"delete",rid)
