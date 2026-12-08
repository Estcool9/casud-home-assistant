import importlib.util
from pathlib import Path
from datetime import date
import unittest
spec=importlib.util.spec_from_file_location("model",Path(__file__).parents[1]/"custom_components/casud/model.py")
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class ModelTests(unittest.TestCase):
    def fixture(self):
        return {"annee":2026,"mis_a_jour":"2026-01-01","calendriers":[{"code":"Example-A","pdf":"https://www.casud.re/example-2026.pdf","OM":list(range(1,365,7)),"CS":list(range(2,365,14)),"DV":list(range(3,365,14)),"EN":list(range(4,365,28))}]}
    def test_exact(self):
        x=m.parse(self.fixture(),"Example-A",date(2026,1,1))
        self.assertEqual(x["dates"]["CS"][:2],["2026-01-02","2026-01-16"])
    def test_empty(self):
        x=self.fixture();x["calendriers"][0]["CS"]=[]
        with self.assertRaises(ValueError):m.parse(x,"Example-A",date(2026,1,1))
    def test_expired(self):
        with self.assertRaises(ValueError):m.parse(self.fixture(),"Example-A",date(2027,1,1))
    def test_duplicate(self):
        x=self.fixture();x["calendriers"][0]["CS"]+=[2]
        with self.assertRaises(ValueError):m.parse(x,"Example-A",date(2026,1,1))
