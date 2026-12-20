const BASE="http://127.0.0.1:8765";
const $=id=>document.getElementById(id);
async function api(path,method="GET",body){
 const {token}=await chrome.storage.local.get("token");
 if(!token)throw Error("Pair ApplyPilot in settings first.");
 const r=await fetch(BASE+path,{method,headers:{"Authorization":"Bearer "+token,"Content-Type":"application/json"},...(body===undefined?{}:{body:JSON.stringify(body)})});
 if(!r.ok){let x;try{x=await r.json()}catch{};throw Error(typeof x?.detail==="string"?x.detail:JSON.stringify(x?.detail||r.status));}
 return r;
}
async function json(path,method,body){return (await api(path,method,body)).json()}
function msg(s){$("message").textContent=s;}
function run(fn){return async function(e){e?.preventDefault();const button=e?.currentTarget;if(button?.dataset.busy)return;if(button)button.dataset.busy="1";try{await fn()}catch(e){msg(e.message||String(e))}finally{if(button)delete button.dataset.busy}}}
async function download(id,kind){const r=await api("/jobs/"+id+"/resume/"+kind);const url=URL.createObjectURL(await r.blob());const a=document.createElement("a");a.href=url;a.download="ApplyPilot-"+id.slice(0,8)+"."+kind;a.click();setTimeout(()=>URL.revokeObjectURL(url),30000)}
