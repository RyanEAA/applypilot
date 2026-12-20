"""Loopback-only HTTP bridge for Chrome. All data operations require token."""
import hmac, os, re
from fastapi import FastAPI, HTTPException, Request, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field
from typing import Literal
from .core import Store, Job, Profile
from .resume import prepare

def create_app(store=None):
    store=store or Store(); token=store.token()
    app=FastAPI(title="ApplyPilot",docs_url=None,redoc_url=None,openapi_url=None)
    app.add_middleware(CORSMiddleware,allow_origin_regex=r"chrome-extension://[a-p]{32}",allow_methods=["GET","POST","PUT"],allow_headers=["Authorization","Content-Type"])
    @app.middleware("http")
    async def protect(request: Request,call_next):
        if request.headers.get("host","").split(":")[0] not in {"127.0.0.1","localhost","testserver"}:
            return JSONResponse({"detail":"Invalid host"},status_code=403)
        response=await call_next(request); response.headers["Cache-Control"]="no-store"; return response
    def auth(request:Request):
        supplied=request.headers.get("Authorization","")
        if not hmac.compare_digest(supplied,"Bearer "+token): raise HTTPException(401,"Invalid local token")
    @app.exception_handler(ValueError)
    async def bad(request,e): return JSONResponse({"detail":str(e)},status_code=409)
    @app.exception_handler(KeyError)
    async def missing(request,e): return JSONResponse({"detail":"Not found"},status_code=404)
    deps=[Depends(auth)]
    class Prep(BaseModel): mode: Literal["local","codex"]="local"
    class Approval(BaseModel): draft_id:str
    class Receipt(Approval):
        receipt: str = Field(min_length=12,max_length=4000)
        url: str = ""
    @app.get("/health",dependencies=deps)
    def health(): return {"status":"ready","codex_enabled":os.environ.get("APPLYPILOT_ENABLE_CODEX")=="1"}
    @app.put("/profile",dependencies=deps)
    def profile(p:Profile): return store.put_profile(p)
    @app.get("/profile",dependencies=deps)
    def get_profile(): return store.profile().model_dump()
    @app.post("/jobs",dependencies=deps)
    def add(j:Job): return store.add(j)
    @app.get("/jobs",dependencies=deps)
    def jobs(): return store.list()
    @app.get("/jobs/{id}",dependencies=deps)
    def job(id:str): return store.get(id)
    @app.post("/jobs/{id}/prepare",dependencies=deps)
    def prep(id:str,p:Prep): return prepare(store,id,p.mode)
    @app.post("/jobs/{id}/approve",dependencies=deps)
    def approve(id:str,p:Approval): return store.approve(id,p.draft_id)
    @app.post("/jobs/{id}/receipt",dependencies=deps)
    def receipt(id:str,p:Receipt): return store.record(id,p.draft_id,p.receipt,p.url)
    @app.get("/jobs/{id}/events",dependencies=deps)
    def events(id:str): store.get(id); return store.events(id)
    @app.get("/jobs/{id}/resume/{kind}",dependencies=deps)
    def download(id:str,kind:Literal["pdf","docx"]):
        draft=store.get(id)["draft"]
        if not draft: raise ValueError("Prepare a resume first")
        path=store.artifacts/draft["id"]/("resume."+kind)
        if not path.is_file(): raise KeyError("Missing artifact")
        return FileResponse(path,filename="tailored-resume."+kind)
    return app
