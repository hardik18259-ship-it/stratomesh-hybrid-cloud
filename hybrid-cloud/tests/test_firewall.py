import importlib.machinery, importlib.util, unittest
from unittest.mock import patch
loader=importlib.machinery.SourceFileLoader("ufw_helper","scripts/hybrid-firewall")
spec=importlib.util.spec_from_loader(loader.name,loader); helper=importlib.util.module_from_spec(spec);loader.exec_module(helper)
RID="hc-"+"a"*32
STATUS=f"""Status: active
     To                         Action      From
     --                         ------      ----
[ 1] 22/tcp                     ALLOW IN    192.168.56.101       # controller ssh
[ 2] 8081/tcp                   ALLOW IN    192.168.56.1          # {RID}
[ 3] 8082/tcp                   ALLOW IN    Anywhere
[ 4] 8082/tcp (v6)              ALLOW IN    Anywhere (v6)
"""
class FirewallTests(unittest.TestCase):
    def test_managed_only(self):
        with patch.object(helper,"run",return_value=STATUS):
            self.assertEqual(helper.managed(),{RID:dict(id=RID,port=8081,protocol="tcp",source="192.168.56.1/32",number=2)})
    def test_external_duplicate(self):
        with patch.object(helper,"run",return_value=STATUS) as run:
            with self.assertRaises(ValueError): helper.add("hc-"+"b"*32,8082,"tcp","0.0.0.0/0")
            run.assert_called_once_with("status","numbered")
    def test_inactive(self):
        with patch.object(helper,"run",return_value="Status: inactive"):
            with self.assertRaises(RuntimeError): helper.managed()
