"""CLI: serve, import verified JSON, collect source text without model calls."""
import argparse,json,hashlib,re
from pathlib import Path
from .core import Store,Profile
def extract(path):
    suffix=path.suffix.lower()
    if suffix==".pdf":
        from pypdf import PdfReader
        return "\n".join(p.extract_text() or "" for p in PdfReader(path).pages)
    if suffix==".docx":
        from docx import Document
        d=Document(path)
        return "\n".join([p.text for p in d.paragraphs]+[c.text for table in d.tables for row in table.rows for c in row.cells])
    if suffix in {".txt",".md",".markdown"}: return path.read_text(encoding="utf-8")
    raise ValueError("Supported source types: PDF, DOCX, TXT, MD")

def candidate_profile(name, sources):
    """Collect conservative extractive candidate facts. Never mark them verified."""
    facts=[]
    for item in sources:
        source=str(item["source"])
        title=Path(source).stem[:120] or "Source material"
        text=str(item["text"])
        lines=[]; in_fence=False
        for line in text.splitlines():
            t=line.strip()
            if t.startswith(("```","~~~")): in_fence=not in_fence;continue
            if in_fence:continue
            t=re.sub(r"^[-*•] +","",t)
            if 35<=len(t)<=450 and not t.startswith(("#","http","<","|","![")) and len(t.split())>=6 and t not in lines:
                lines.append(t)
        for i in range(0,min(len(lines),32),4):
            batch=lines[i:i+4]
            id=hashlib.sha256((source+"\n"+str(i)+"\n"+"\n".join(batch)).encode()).hexdigest()[:20]
            if any(f["id"]==id for f in facts):continue
            facts.append({"id":id,"title":title,"category":"Review candidates","bullets":batch,"tags":[],"source":source[:500],"verified":False})
    return {"name":name,"contact":{},"education":[],"skills":[],"facts":facts[:200]}

def main():
    ap=argparse.ArgumentParser(); sub=ap.add_subparsers(dest="cmd",required=True)
    serve=sub.add_parser("serve")
    imp=sub.add_parser("import-profile"); imp.add_argument("file",type=Path)
    src=sub.add_parser("collect-sources"); src.add_argument("files",nargs="+",type=Path); src.add_argument("--output",required=True,type=Path)
    draft=sub.add_parser("draft-profile");draft.add_argument("sources",type=Path);draft.add_argument("--name",required=True);draft.add_argument("--output",required=True,type=Path)
    args=ap.parse_args()
    if args.cmd=="draft-profile":
        data=candidate_profile(args.name,json.loads(args.sources.read_text()))
        with args.output.open("x",encoding="utf-8") as f: json.dump(data,f,indent=2,ensure_ascii=False)
        args.output.chmod(0o600);print("Unverified candidate profile created. Review, edit, and verify each claim before saving.");return
    if args.cmd=="collect-sources":
        data=[{"source":str(p),"text":extract(p),"verified":False} for p in args.files]
        with args.output.open("x",encoding="utf-8") as f: json.dump(data,f,indent=2,ensure_ascii=False)
        args.output.chmod(0o600); print("Collected text only. Convert to verified profile after checking each claim.");return
    store=Store()
    if args.cmd=="import-profile": print(store.put_profile(Profile.model_validate_json(args.file.read_text())));return
    import uvicorn
    from .api import create_app
    print("Local Chrome pairing token (keep private):",store.token(),flush=True)
    uvicorn.run(create_app(store),host="127.0.0.1",port=8765,access_log=False)
if __name__=="__main__": main()
