"""Offline smoke of the exact embedded workflow steps. No real API or remote repository."""
import contextlib
import hashlib
import http.client
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

WORKFLOW = Path(__file__).resolve().parents[1]/".github/workflows/release.yml"

def extract(name):
    lines = WORKFLOW.read_text(encoding="utf-8").splitlines()
    start = lines.index("      - name: "+name)
    start = lines.index("        run: |",start)+1
    out=[]
    for line in lines[start:]:
        if line and not line.startswith("          "):
            break
        out.append(line[10:] if line else "")
    return "\n".join(out)+"\n"

BUILD=compile(extract("Build and validate candidate"),"<build workflow>","exec")
DRAFT=compile(extract("Verify and create draft"),"<draft workflow>","exec")
NOTIFICATION=extract("Safe status summary")
TAG="v1.2.3-rc.1"
ASSET="ExampleProduct.ymme"
ADAPTER=r"""
param($Version,$OutputDirectory,$SourceSha,$ToolchainReport)
$ErrorActionPreference='Stop'
if ($env:FIXTURE_FAIL -eq 'true') { throw 'Synthetic test failed' }
[IO.File]::WriteAllText((Join-Path $OutputDirectory 'ExampleProduct.ymme'), "fixture:$Version")
if ($env:FIXTURE_EXTRA -eq 'true') { [IO.File]::WriteAllText((Join-Path $OutputDirectory 'extra.txt'), 'unexpected') }
[IO.File]::WriteAllText($ToolchainReport, '["fixture:1.0"]')
"""

class FakeApi:
    """Stub HTTPS connection; no network. Validates method, host and payload."""
    def __init__(self, sha, existing=None, moved=False, bad_upload=False, bad_final=False, list_error=False, annotated=False):
        self.sha=sha
        self.existing=existing
        self.moved=moved
        self.bad_upload=bad_upload
        self.bad_final=bad_final
        self.list_error=list_error
        self.annotated=annotated
        self.posts=[]
        self.assets=[]
        self.created=False
        self.queries=[]
    def connect(self,host,timeout):
        outer=self
        class Connection:
            def request(self,method,endpoint,body=None,headers=None):
                assert host in ["api.github.com","uploads.github.com"]
                assert headers["Authorization"]=="Bearer TEST-NOT-A-REAL-TOKEN"
                outer.queries.append((host,method,endpoint))
                data=body.read() if hasattr(body,"read") else body
                path=urlsplit(endpoint).path
                status=200
                if host=="uploads.github.com":
                    assert outer.created and method=="POST" and path.endswith("/7/assets")
                    assert int(headers["Content-Length"])==len(data)
                    name=parse_qs(urlsplit(endpoint).query)["name"][0]
                    outer.posts.append(("upload",name))
                    result=dict(name=name,state="uploaded",size=len(data),digest="sha256:"+hashlib.sha256(data).hexdigest())
                    outer.assets.append(result.copy())
                    if outer.bad_upload:
                        result["digest"]="sha256:"+"0"*64
                elif path.endswith("/git/ref/tags/"+TAG):
                    result={"object":{"type":"tag" if outer.annotated else "commit","sha":"b"*40 if outer.annotated else ("a"*40 if outer.moved else outer.sha)}}
                elif path.endswith("/git/tags/"+"b"*40):
                    result={"object":{"type":"commit","sha":"a"*40 if outer.moved else outer.sha}}
                elif path.endswith("/releases") and method=="GET":
                    if outer.list_error:
                        status=403
                        result={"error":"mock authorization"}
                    else:
                        result=[] if outer.existing is None else [{"tag_name":TAG,"draft":outer.existing}]
                elif path.endswith("/releases") and method=="POST":
                    payload=json.loads(data)
                    assert payload["tag_name"]==TAG and payload["target_commitish"]==outer.sha
                    assert payload["draft"] is True and payload["prerelease"] is True
                    outer.posts.append(("create",TAG))
                    outer.created=True
                    result={"tag_name":TAG,"draft":True,"id":7}
                elif path.endswith("/releases/7"):
                    assert outer.created and method=="GET"
                    result={"tag_name":TAG,"draft":True}
                elif path.endswith("/releases/7/assets"):
                    result=[a.copy() for a in outer.assets]
                    if outer.bad_final:
                        result[-1]["digest"]=None
                else:
                    raise AssertionError("Unexpected endpoint "+endpoint)
                self.response=type("Response",(),{"status":status,"read":lambda _self:json.dumps(result).encode()})()
            def getresponse(self):
                return self.response
            def close(self):
                pass
        return Connection()

class Smoke(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workspace_temp=tempfile.TemporaryDirectory(prefix="ds-smoke-fixture-")
        cls.workspace=Path(cls.workspace_temp.name)
        (cls.workspace/"scripts").mkdir()
        (cls.workspace/"scripts/release-build.ps1").write_text(ADAPTER,encoding="utf-8")
        subprocess.run(["git","init","-q",str(cls.workspace)],check=True)
        subprocess.run(["git","-C",str(cls.workspace),"add","."],check=True)
        subprocess.run(["git","-C",str(cls.workspace),"-c","user.name=OfflineFixture","-c","user.email=fixture@example.invalid",
            "-c","commit.gpgsign=false","commit","-qm","test fixture"],check=True)
        cls.sha=subprocess.check_output(["git","-C",str(cls.workspace),"rev-parse","HEAD"],text=True).strip()
    @classmethod
    def tearDownClass(cls):
        cls.workspace_temp.cleanup()
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix="ds-smoke-run-")
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.env={
            "GITHUB_ACTIONS":"true","HOSTED_ENV":"github-hosted","GITHUB_SERVER_URL":"https://github.com",
            "GITHUB_SHA":self.sha,"GITHUB_REPOSITORY":"example/fixture","GITHUB_RUN_ID":"1234","GITHUB_RUN_ATTEMPT":"1",
            "REHEARSAL":"false","GITHUB_REF_NAME":TAG,"GITHUB_REF_TYPE":"tag","GITHUB_EVENT_NAME":"push",
            "GITHUB_REF":"refs/tags/"+TAG,"EXPECTED_ASSETS":json.dumps([ASSET]),
            "GITHUB_WORKSPACE":str(self.workspace),"RUNNER_TEMP":str(self.root),
            "GITHUB_OUTPUT":str(self.root/"output.txt"),"GH_TOKEN":"TEST-NOT-A-REAL-TOKEN",
            "FIXTURE_FAIL":"false","FIXTURE_EXTRA":"false"
        }
    def build(self,**updates):
        with patch.dict(os.environ,self.env|updates):
            exec(BUILD,{})
        return self.root/"development-support-1234-1"/"bundle"
    def candidate(self):
        target=self.root/"development-support-candidate"
        shutil.copytree(self.build(),target)
        return target
    def draft(self,api,**updates):
        with patch.dict(os.environ,self.env|updates),patch.object(http.client,"HTTPSConnection",api.connect):
            exec(DRAFT,{})
    def test_build_and_draft(self):
        target=self.candidate()
        api=FakeApi(self.sha,annotated=True)
        self.draft(api)
        self.assertEqual(len(api.posts),4)
        self.assertEqual({a["name"] for a in api.assets},{ASSET,"BUILD-PROVENANCE.json","SHA256SUMS.txt"})
        for asset in api.assets:
            self.assertEqual(asset["digest"],"sha256:"+hashlib.sha256((target/asset["name"]).read_bytes()).hexdigest())
    def test_manual_rehearsal(self):
        b=self.build(REHEARSAL="true",GITHUB_EVENT_NAME="workflow_dispatch",GITHUB_REF_TYPE="branch",
                     GITHUB_REF="refs/heads/main",GITHUB_REF_NAME="main")
        m=json.loads((b/"BUILD-PROVENANCE.json").read_text())
        self.assertEqual(m["tag"],"")
        self.assertEqual(m["version"],"0.0.0-rehearsal")
    def test_rehearsal_no_draft(self):
        api=FakeApi(self.sha)
        with self.assertRaises(RuntimeError):
            self.draft(api,REHEARSAL="true",GITHUB_EVENT_NAME="workflow_dispatch")
        self.assertEqual(api.posts,[])
    def test_invalid_tag(self):
        with self.assertRaises(RuntimeError):
            self.build(GITHUB_REF_NAME="vnot-a-version",GITHUB_REF="refs/tags/vnot-a-version")
    def test_invalid_prerelease_zero(self):
        with self.assertRaises(RuntimeError):
            self.build(GITHUB_REF_NAME="v1.2.3-01",GITHUB_REF="refs/tags/v1.2.3-01")
    def test_duplicate_asset_case(self):
        with self.assertRaises(RuntimeError):
            self.build(EXPECTED_ASSETS='["ExampleProduct.ymme","exampleproduct.ymme"]')
    def test_extra_manifest_field(self):
        target=self.candidate()
        p=target/"BUILD-PROVENANCE.json"
        manifest=json.loads(p.read_text())
        manifest["unexpected"]="should-not-leave-builder"
        p.write_text(json.dumps(manifest))
        api=FakeApi(self.sha)
        with self.assertRaises(RuntimeError):
            self.draft(api)
        self.assertEqual(api.queries,[])
    def test_wrong_sha(self):
        with self.assertRaises(RuntimeError):
            self.build(GITHUB_SHA="a"*40)
    def test_self_hosted(self):
        with self.assertRaises(RuntimeError):
            self.build(HOSTED_ENV="self-hosted")
    def test_adapter_failure(self):
        with self.assertRaises(subprocess.CalledProcessError):
            self.build(FIXTURE_FAIL="true")
    def test_extra_file(self):
        with self.assertRaises(RuntimeError):
            self.build(FIXTURE_EXTRA="true")
    def test_unsafe_asset(self):
        with self.assertRaises(RuntimeError):
            self.build(EXPECTED_ASSETS='["../bad.zip"]')
    def test_tampered_asset(self):
        target=self.candidate()
        (target/ASSET).write_bytes(b"tampered")
        api=FakeApi(self.sha)
        with self.assertRaises(RuntimeError):
            self.draft(api)
        self.assertEqual(api.queries,[])
    def test_wrong_manifest_sha(self):
        target=self.candidate()
        p=target/"BUILD-PROVENANCE.json"
        manifest=json.loads(p.read_text())
        manifest["sourceSha"]="a"*40
        p.write_text(json.dumps(manifest))
        api=FakeApi(self.sha)
        with self.assertRaises(RuntimeError):
            self.draft(api)
        self.assertEqual(api.queries,[])
    def test_existing_draft(self):
        self.candidate()
        api=FakeApi(self.sha,existing=True)
        with self.assertRaises(RuntimeError):
            self.draft(api)
        self.assertEqual(api.posts,[])
    def test_existing_public(self):
        self.candidate()
        api=FakeApi(self.sha,existing=False)
        with self.assertRaises(RuntimeError):
            self.draft(api)
        self.assertEqual(api.posts,[])
    def test_listing_error_not_absence(self):
        self.candidate()
        api=FakeApi(self.sha,list_error=True)
        with self.assertRaises(RuntimeError):
            self.draft(api)
        self.assertEqual(api.posts,[])
    def test_moved_tag(self):
        self.candidate()
        api=FakeApi(self.sha,moved=True)
        with self.assertRaises(RuntimeError):
            self.draft(api)
        self.assertEqual(api.posts,[])
    def test_upload_digest_mismatch(self):
        self.candidate()
        api=FakeApi(self.sha,bad_upload=True)
        with self.assertRaises(RuntimeError):
            self.draft(api)
        self.assertEqual(api.posts,[("create",TAG),("upload",ASSET)])
    def test_final_digest_mismatch(self):
        self.candidate()
        api=FakeApi(self.sha,bad_final=True)
        with self.assertRaises(RuntimeError):
            self.draft(api)
        self.assertEqual(len(api.posts),4)
    def test_failure_notification(self):
        p=self.root/"status.ps1"
        p.write_text(NOTIFICATION,encoding="utf-8")
        summary=self.root/"summary.md"
        env=os.environ|{"BUILD_RESULT":"failure","DRAFT_RESULT":"skipped","REHEARSAL":"false",
                        "GITHUB_STEP_SUMMARY":str(summary)}
        result=subprocess.run(["pwsh","-NoProfile","-File",str(p)],env=env,check=True,capture_output=True,text=True)
        self.assertIn("::error",result.stdout)
        self.assertIn("Build: failure",summary.read_text(encoding="utf-8-sig"))
    def test_static_safety(self):
        text=WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("persist-credentials: false",text)
        self.assertIn("if: ${{ !inputs.rehearsal }}",text)
        self.assertEqual(text.count("contents: write"),1)
        for use in re.findall(r"uses: ([^\s]+)",text):
            self.assertRegex(use,r"@[a-f0-9]{40}$")
        self.assertNotIn("draft=False",text)
        self.assertNotIn("method=\"PATCH\"",text)
        self.assertIn("if: ${{ always() }}",text)

if __name__=="__main__":
    unittest.main(verbosity=2)
