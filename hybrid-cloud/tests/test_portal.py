import os, tempfile, unittest, json
from unittest.mock import patch
from pathlib import Path
os.environ["HC_MODE"]="demo"
TMP=tempfile.TemporaryDirectory()
os.environ["HC_DB"]=str(Path(TMP.name)/"test.db")
from fastapi.testclient import TestClient
from portal import app, core

class Validation(unittest.TestCase):
    def test_cidr(self): self.assertEqual(core.validate_rule(8081,"tcp","192.168.1.5/24")["source"],"192.168.1.0/24")
    def test_management(self):
        for p in [0,22,8000,8080,51820,65536]:
            with self.assertRaises(ValueError): core.validate_rule(p,"tcp","0.0.0.0/0")
    def test_injection(self):
        for source in ["1.2.3.4; whoami","::1","any"]:
            with self.assertRaises(ValueError): core.validate_rule(8081,"tcp",source)
    def test_modes(self):
        with self.assertRaises(ValueError): core.select_targets(app.TARGETS,"hybrid",["azure-1"])
        with self.assertRaises(ValueError): core.select_targets(app.TARGETS,"private",["local-1","azure-1"])
        self.assertEqual(len(core.select_targets(app.TARGETS,"hybrid",["local-1","local-2","azure-1"])),3)
    def test_azure_adapter(self):
        rule={"port":8081,"protocol":"tcp","source":"192.0.2.0/24"}
        rid="hc-"+"a"*32
        target={"type":"public"}
        with patch.object(core,"list_rules",side_effect=[[],[{"id":rid,**rule}]]),patch.object(core,"azure_all",return_value=[{"priority":200}]),patch.object(core,"az") as az:
            core.change_rule(target,"add",rid,rule)
            args=az.call_args.args[1]
            self.assertIn("201",args)
            self.assertIn("192.0.2.0/24",args)
        with patch.object(core,"list_rules",side_effect=[[{"id":rid,**rule}],[{"id":rid,**rule}]]),patch.object(core,"az") as az:
            core.change_rule(target,"update",rid,rule)
            self.assertEqual(az.call_args.args[1][0],"update")
        with patch.object(core,"list_rules",side_effect=[[{"id":rid,**rule}],[]]),patch.object(core,"az") as az:
            core.change_rule(target,"delete",rid); self.assertEqual(az.call_args.args[1],["delete","--name",rid])
    def test_jenkins_queue(self):
        env={"HC_JENKINS_URL":"http://localhost:8080","HC_JENKINS_JOB":"hybrid-deploy","HC_JENKINS_USER":"admin","HC_JENKINS_TOKEN":"fake"}
        with patch.dict(os.environ,env):
            j=core.Jenkins()
            with patch.object(j,"request",return_value=({"Location":"http://localhost:8080/queue/item/42/"},b"")) as req:
                self.assertEqual(j.start({"targets":["local-1"]}),42)
                self.assertEqual(req.call_args.args[0],"/job/hybrid-deploy/buildWithParameters")
class API(unittest.TestCase):
    def setUp(self): self.c=TestClient(app.app,headers={"X-Portal-Request":"1"})
    def test_overview(self):
        r=self.c.get("/api/overview");self.assertEqual(r.status_code,200);self.assertTrue(r.json()["demo"])
        self.assertEqual(len(r.json()["targets"]),3)
    def test_csrf(self): self.assertEqual(TestClient(app.app).post("/api/targets/local-1/check").status_code,403)
    def test_deployment(self):
        r=self.c.post("/api/deployments",json={"name":"demo","mode":"hybrid","targets":["local-1","azure-1"]});self.assertEqual(r.status_code,200)
        self.assertIn("[SIMULATION]",self.c.get(f"/api/deployments/{r.json()['id']}/logs").json()["text"])
        self.assertEqual(self.c.post("/api/deployments",json={"name":"demo","mode":"hybrid","targets":["azure-1"]}).status_code,400)
    def test_live_jenkins_flow_mocked(self):
        from unittest.mock import MagicMock
        j=MagicMock()
        j.start.return_value=19
        j.queue.return_value={"executable":{"number":7}}
        j.build.return_value={"building":False,"result":"SUCCESS"}
        j.logs.return_value="Real adapter mocked output"
        env={"HC_PORTAL_USER":"a","HC_PORTAL_PASSWORD":"test-password"}
        with patch.object(app,"DEMO",False),patch.dict(os.environ,env),patch.object(core,"Jenkins",return_value=j):
            self.assertEqual(self.c.get("/api/overview").status_code,401)
            self.c.auth=("a","test-password")
            res=self.c.post("/api/deployments",json={"name":"live mock","mode":"public","targets":["azure-1"]})
            self.assertEqual(res.status_code,200)
            did=res.json()["id"]
            payload=j.start.call_args.args[0]
            self.assertEqual(payload["targets"],["azure-1"])
            log=self.c.get("/api/deployments/"+did+"/logs")
            self.assertEqual(log.json(),{"text":"Real adapter mocked output","status":"SUCCESS"})
    def test_firewall_crud(self):
        p="/api/targets/local-1/rules"
        rule={"port":8081,"protocol":"tcp","source":"192.168.56.1"}
        res=self.c.post(p,json=rule);self.assertEqual(res.status_code,200);rid=res.json()["id"]
        self.assertIn({"id":rid,"port":8081,"protocol":"tcp","source":"192.168.56.1/32"},self.c.get(p).json())
        self.assertEqual(self.c.put(p+"/"+rid,json={**rule,"port":8082}).status_code,200)
        self.assertEqual(self.c.delete(p+"/"+rid).status_code,200)
        self.assertEqual(self.c.delete(p+"/"+rid).status_code,400)
        self.assertEqual(self.c.post(p,json={**rule,"port":22}).status_code,400)
if __name__=="__main__": unittest.main()
