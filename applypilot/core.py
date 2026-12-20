"""Local application records, evidence-based resume preparation, and review."""
import hashlib, json, os, re, secrets, sqlite3, uuid
from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode
from contextlib import contextmanager
from pydantic import BaseModel, Field, field_validator

def now(): return datetime.now(timezone.utc).isoformat()
def digest(obj): return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
def uid(): return uuid.uuid4().hex
def safe_url(value):
    if not value: return ""
    u=urlsplit(value)
    if u.scheme != "https" or not u.hostname or u.username or u.password:
        raise ValueError("Use an HTTPS URL without credentials.")
    if u.hostname in {"localhost","127.0.0.1","::1"}: raise ValueError("External URL required")
    return value
def canonical(value):
    u=urlsplit(safe_url(value)); return urlunsplit((u.scheme,u.netloc.lower(),u.path.rstrip("/"),urlencode(sorted((k,v) for k,v in parse_qsl(u.query,keep_blank_values=True) if not k.lower().startswith("utm_") and k.lower() not in {"searchid","ref","source","trackingid"})),""))
class Fact(BaseModel):
    id: str = Field(min_length=1,max_length=100,pattern=r"^[A-Za-z0-9_-]+$")
    title: str = Field(min_length=1,max_length=180)
    category: str = Field(default="Projects",max_length=60)
    bullets: list[str] = Field(min_length=1,max_length=8)
    tags: list[str] = Field(default_factory=list,max_length=40)
    source: str = Field(min_length=1,max_length=500)
    verified: bool = False
class Profile(BaseModel):
    name: str = Field(min_length=1,max_length=120)
    contact: dict[str,str] = Field(default_factory=dict)
    education: list[str] = Field(default_factory=list,max_length=12)
    skills: list[str] = Field(default_factory=list,max_length=100)
    facts: list[Fact] = Field(default_factory=list,max_length=200)
    @field_validator("facts")
    @classmethod
    def distinct(cls,v):
        if len({f.id for f in v})!=len(v): raise ValueError("Duplicate fact IDs")
        return v
    @field_validator("contact")
    @classmethod
    def contact_keys(cls,v):
        allowed={"first_name","last_name","email","phone","city","linkedin","github","website"}
        if set(v)-allowed: raise ValueError("Unsupported contact fields; do not store sensitive screening answers")
        if any(len(x)>300 for x in v.values()): raise ValueError("Contact value too long")
        return v
class Job(BaseModel):
    title: str = Field(min_length=1,max_length=250)
    company: str = Field(min_length=1,max_length=250)
    source_url: str
    portal_url: str = ""
    description: str = Field(min_length=20,max_length=30000)
    @field_validator("source_url","portal_url")
    @classmethod
    def urls(cls,v): return safe_url(v)
    @field_validator("source_url")
    @classmethod
    def required_url(cls,v):
        if not v: raise ValueError("Source URL is required")
        return v
class Store:
    def __init__(self,root=None):
        self.root=Path(root or os.environ.get("APPLYPILOT_HOME",str(Path.home()/".applypilot"))).expanduser().resolve()
        self.root.mkdir(mode=0o700,parents=True,exist_ok=True)
        self.db=self.root/"applications.sqlite"
        self.artifacts=self.root/"resumes"; self.artifacts.mkdir(mode=0o700,exist_ok=True)
        with self.connect() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS profile (id INTEGER PRIMARY KEY CHECK(id=1), body TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS jobs (id TEXT PRIMARY KEY, source_key TEXT UNIQUE NOT NULL, body TEXT NOT NULL, state TEXT NOT NULL, draft TEXT, evidence TEXT, created TEXT NOT NULL, updated TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS events (seq INTEGER PRIMARY KEY AUTOINCREMENT, job_id TEXT NOT NULL, event TEXT NOT NULL, at TEXT NOT NULL, detail TEXT NOT NULL);
            """)
        os.chmod(self.db,0o600)
    @contextmanager
    def connect(self):
        c=sqlite3.connect(self.db,timeout=15); c.row_factory=sqlite3.Row
        try:
            yield c; c.commit()
        except BaseException: c.rollback(); raise
        finally: c.close()
    def token(self):
        path=self.root/"token"
        try:
            fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
            with os.fdopen(fd,"w") as f: f.write(secrets.token_urlsafe(32))
        except FileExistsError: pass
        token=path.read_text().strip()
        if len(token)<32: raise RuntimeError("Local token file is invalid. Stop server and remove it to re-pair.")
        return token
    def put_profile(self,p):
        payload=p.model_dump()
        with self.connect() as c: c.execute("INSERT INTO profile VALUES(1,?) ON CONFLICT(id) DO UPDATE SET body=excluded.body",(json.dumps(payload),))
        return {"revision":digest(payload),"verified_facts":sum(f.verified for f in p.facts)}
    def profile(self):
        with self.connect() as c: row=c.execute("SELECT body FROM profile WHERE id=1").fetchone()
        if not row: raise ValueError("Import and verify a career profile first.")
        return Profile.model_validate_json(row[0])
    def _decode(self,r):
        if not r: raise KeyError("Job not found")
        d=dict(r); d.update(json.loads(d.pop("body")))
        for key in ("draft","evidence"):
            if d[key]: d[key]=json.loads(d[key])
        return d
    def get(self,id):
        with self.connect() as c: return self._decode(c.execute("SELECT * FROM jobs WHERE id=?",(id,)).fetchone())
    def list(self):
        with self.connect() as c: return [self._decode(r) for r in c.execute("SELECT * FROM jobs ORDER BY updated DESC")]
    def _event(self,c,id,event,detail):
        c.execute("INSERT INTO events(job_id,event,at,detail) VALUES(?,?,?,?)",(id,event,now(),json.dumps(detail)))
    def add(self,j):
        key=canonical(j.source_url)
        with self.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            existing=c.execute("SELECT * FROM jobs WHERE source_key=?",(key,)).fetchone()
            if not existing and j.portal_url:
                # Cross-source duplicate only if exact destination URL (including requisition query).
                existing=next((r for r in c.execute("SELECT * FROM jobs") if json.loads(r["body"]).get("portal_url")==j.portal_url),None)
            if existing: return self._decode(existing)
            id=uid(); t=now()
            c.execute("INSERT INTO jobs VALUES (?,?,?,?,NULL,NULL,?,?)",(id,key,j.model_dump_json(),"CAPTURED",t,t))
            self._event(c,id,"CAPTURED",{})
        return self.get(id)
    def transition(self,id,expected,target,draft=None,evidence=None,check_revision=None,expected_draft=None):
        with self.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            row=self._decode(c.execute("SELECT * FROM jobs WHERE id=?",(id,)).fetchone())
            if row["state"] not in expected: raise ValueError(f"Cannot transition {row['state']} to {target}")
            if expected_draft and (row["draft"] or {}).get("id")!=expected_draft: raise ValueError("Draft changed; review current version")
            if check_revision:
                p=c.execute("SELECT body FROM profile WHERE id=1").fetchone()
                if not p or digest(json.loads(p[0]))!=check_revision: raise ValueError("Profile changed; prepare again")
            c.execute("UPDATE jobs SET state=?, draft=?, evidence=?, updated=? WHERE id=?",(target,json.dumps(draft if draft is not None else row["draft"]),json.dumps(evidence if evidence is not None else row["evidence"]),now(),id))
            self._event(c,id,target,{"draft_id":(draft or row["draft"] or {}).get("id")})
        return self.get(id)
    def approve(self,id,draft_id):
        job=self.get(id); draft=job["draft"]
        if not draft or draft["id"]!=draft_id: raise ValueError("Draft changed; review the current version")
        return self.transition(id,{"DRAFT_READY"},"APPROVED",check_revision=draft["profile_revision"],expected_draft=draft_id)
    def record(self,id,draft_id,receipt,confirmation_url):
        job=self.get(id)
        if not job["draft"] or job["draft"]["id"]!=draft_id: raise ValueError("Wrong draft")
        if len(receipt.strip())<12: raise ValueError("Provide useful confirmation evidence")
        if confirmation_url: safe_url(confirmation_url)
        return self.transition(id,{"APPROVED"},"USER_CONFIRMED",evidence={"receipt":receipt.strip(),"url":confirmation_url,"recorded_at":now(),"verification":"user-attested; not independently verified"},expected_draft=draft_id)
    def events(self,id):
        with self.connect() as c: return [dict(r) for r in c.execute("SELECT * FROM events WHERE job_id=? ORDER BY seq",(id,))]
