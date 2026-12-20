import json, os, tempfile, unittest
from pathlib import Path
from fastapi.testclient import TestClient
from pypdf import PdfReader
from docx import Document
from applypilot.core import Store, Profile
from applypilot.api import create_app
from unittest.mock import patch
from applypilot.__main__ import extract, candidate_profile
from applypilot.resume import codex_select

PROFILE=json.loads((Path(__file__).parents[1]/"examples/profile.json").read_text())
JOB={"title":"Machine Learning Research Intern","company":"Example Employer","source_url":"https://example.com/jobs/123?searchId=one","portal_url":"https://careers.example.org/job/123","description":"Research neural networks and machine learning with Python and PyTorch."}
class Workflow(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.store=Store(self.temp.name)
        self.c=TestClient(create_app(self.store));self.h={"Authorization":"Bearer "+self.store.token()}
    def tearDown(self):self.c.close();self.temp.cleanup()
    def req(self,method,path,payload=None,status=200,headers=None):
        r=self.c.request(method,path,json=payload,headers=self.h if headers is None else headers)
        self.assertEqual(r.status_code,status,r.text[:500]);return r
    def profile(self):self.req("PUT","/profile",PROFILE)
    def job(self,job=None):return self.req("POST","/jobs",job or JOB).json()
    def draft(self):
        self.profile();j=self.job();return self.req("POST",f"/jobs/{j['id']}/prepare",{"mode":"local"}).json()
    def test_auth_and_host(self):
        self.req("GET","/jobs",status=401,headers={})
        self.req("GET","/jobs",status=403,headers={**self.h,"Host":"untrusted.example"})
    def test_duplicate_and_requisition_query(self):
        j=self.job();self.assertEqual(j["id"],self.job({**JOB,"source_url":JOB["source_url"].replace("one","two")})["id"])
        k=self.job({**JOB,"source_url":"https://example.com/jobs?id=456","portal_url":"https://careers.example.org/job/456"})
        l=self.job({**JOB,"source_url":"https://example.com/jobs?id=789","portal_url":"https://careers.example.org/job/789"})
        self.assertNotEqual(k["id"],l["id"])
    def test_cross_source_duplicate(self):
        a=self.job();b=self.job({**JOB,"source_url":"https://another.example/job/456"});self.assertEqual(a["id"],b["id"])
    def test_end_to_end_and_documents(self):
        j=self.draft();id=j["id"];d=j["draft"];self.assertEqual(j["state"],"DRAFT_READY")
        self.assertEqual(d["facts"][0]["id"],"ml");self.assertNotIn("unverified",[f["id"] for f in d["facts"]])
        p=self.store.artifacts/d["id"]; self.assertTrue((p/"resume.pdf").is_file())
        pdf=" ".join(x.extract_text() for x in PdfReader(p/"resume.pdf").pages)
        doc=" ".join(x.text for x in Document(p/"resume.docx").paragraphs)
        for text in (pdf,doc):
            self.assertIn("Implemented supervised learning experiments",text);self.assertNotIn("This must never appear",text)
        self.req("GET",f"/jobs/{id}/resume/pdf");self.req("GET",f"/jobs/{id}/resume/docx")
        receipt={"draft_id":d["id"],"receipt":"Employer confirmation ABC123","url":"https://careers.example.org/thanks"}
        self.req("POST",f"/jobs/{id}/receipt",receipt,status=409)
        self.req("POST",f"/jobs/{id}/approve",{"draft_id":"wrong"},status=409)
        self.req("POST",f"/jobs/{id}/approve",{"draft_id":d["id"]})
        self.req("POST",f"/jobs/{id}/prepare",{"mode":"local"},status=409)
        done=self.req("POST",f"/jobs/{id}/receipt",receipt).json()
        self.assertEqual(done["state"],"USER_CONFIRMED");self.assertIn("not independently verified",done["evidence"]["verification"])
        self.req("POST",f"/jobs/{id}/receipt",receipt,status=409)
        self.assertEqual([e["event"] for e in self.store.events(id)],["CAPTURED","DRAFT_READY","APPROVED","USER_CONFIRMED"])
        self.assertEqual(Store(self.temp.name).get(id)["state"],"USER_CONFIRMED")
    def test_stale_profile(self):
        j=self.draft();self.req("PUT","/profile",{**PROFILE,"name":"Changed Candidate"})
        self.req("POST",f"/jobs/{j['id']}/approve",{"draft_id":j["draft"]["id"]},status=409)
    def test_stale_draft(self):
        j=self.draft();i=j["id"]
        second=self.req("POST",f"/jobs/{i}/prepare",{"mode":"local"}).json()
        self.assertNotEqual(j["draft"]["id"],second["draft"]["id"])
        self.req("POST",f"/jobs/{i}/approve",{"draft_id":j["draft"]["id"]},status=409)
    def test_no_verified_facts(self):
        self.req("PUT","/profile",{**PROFILE,"facts":[]});j=self.job()
        self.req("POST",f"/jobs/{j['id']}/prepare",{"mode":"local"},status=409)
    def test_codex_off_by_default(self):
        self.profile();j=self.job()
        with patch.dict(os.environ,{"APPLYPILOT_ENABLE_CODEX":"0"}):
            self.req("POST",f"/jobs/{j['id']}/prepare",{"mode":"codex"},status=409)
        self.assertEqual(self.store.get(j["id"])["state"],"CAPTURED")
    def test_invalid_external_url(self):
        self.req("POST","/jobs",{**JOB,"portal_url":"javascript:alert(1)"},status=422)
    def test_candidate_extraction_requires_verification(self):
        profile=candidate_profile("Example",[{"source":"project.md","text":"Implemented a neural network training pipeline using Python and PyTorch."}])
        self.assertEqual(len(profile["facts"]),1);self.assertFalse(profile["facts"][0]["verified"]);Profile.model_validate(profile)
    def test_source_collect(self):
        f=Path(self.temp.name)/"readme.md";f.write_text("project data")
        self.assertEqual(extract(f),"project data")
if __name__=="__main__":unittest.main()
