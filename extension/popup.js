let current=null, plan=null;
async function refresh(preferred){
 const jobs=await json("/jobs"), saved=await chrome.storage.local.get("selectedJob");
 const id=preferred||saved.selectedJob||jobs[0]?.id;
 $("jobs").replaceChildren();for(const j of jobs){const o=document.createElement("option");o.value=j.id;o.textContent=j.company+" — "+j.title;$("jobs").append(o)}
 if(jobs.some(j=>j.id===id))$("jobs").value=id;
 current=jobs.find(j=>j.id===$("jobs").value)||null;plan=null;$("fields").textContent="";
 if(current)await chrome.storage.local.set({selectedJob:current.id});
 $("state").textContent=current?.state||"No jobs yet";
 const d=current?.draft;
 $("review").textContent=d?("Draft "+d.id.slice(0,8)+" · "+d.mode+"\n"+d.name+"\n"+Object.values(d.contact).join(" | ")+"\n"+d.education.join("\n")+"\nReview eligibility: "+(d.eligibility_review||[]).join("; ")+"\nSkills: "+d.skills.join(", ")+"\n\n"+d.facts.map(f=>f.title+"\n"+f.bullets.map(b=>"• "+b).join("\n")+"\nSource: "+f.source).join("\n\n")):"";
 for(const key of ["pdf","docx"])$(key).disabled=!d;
 $("prepare").disabled=!current||!["CAPTURED","DRAFT_READY"].includes(current.state);
 $("approve").disabled=current?.state!=="DRAFT_READY";
 $("open").disabled=!current?.portal_url;
 $("preview").disabled=current?.state!=="APPROVED"||!current.portal_url;
 $("fill").disabled=true;$("record").disabled=current?.state!=="APPROVED";
}
async function tab(){const [t]=await chrome.tabs.query({active:true,currentWindow:true});if(!t?.id)throw Error("No active tab");return t}
async function inject(func,args=[]){const t=await tab();const [r]=await chrome.scripting.executeScript({target:{tabId:t.id},func,args});return {tabId:t.id,value:r.result}}
$("settings").onclick=()=>chrome.runtime.openOptionsPage();
$("capture").onclick=run(async()=>{const {value}=await inject(()=>({title:document.querySelector("h1")?.innerText||document.title,url:location.href,text:window.getSelection()?.toString().trim()||document.querySelector("main,article,[role=main]")?.innerText||""}));$("title").value=value.title.slice(0,250);$("source").value=value.url;$("description").value=value.text.slice(0,30000);msg("Review the role and description; enter employer and portal URL. No page navigation was performed.")});
$("savejob").onclick=run(async()=>{const j=await json("/jobs","POST",{title:$("title").value.trim(),company:$("company").value.trim(),source_url:$("source").value.trim(),portal_url:$("portal").value.trim(),description:$("description").value.trim()});await refresh(j.id);msg("Job saved or existing duplicate selected.")});
$("jobs").onchange=run(async()=>refresh($("jobs").value));
$("prepare").onclick=run(async()=>{if($("mode").value==="codex"&&!confirm("Send this job description and verified project facts to Codex? It may consume your subscription allowance."))return;msg("Preparing…");await json("/jobs/"+current.id+"/prepare","POST",{mode:$("mode").value});await refresh(current.id);msg("Review the draft and download the resume.")});
$("approve").onclick=run(async()=>{if(!confirm("I reviewed the resume, verified facts, contact information, and eligibility requirements for this role."))return;await json("/jobs/"+current.id+"/approve","POST",{draft_id:current.draft.id});await refresh(current.id);msg("Resume approved. This does not submit an application.")});
$("pdf").onclick=run(()=>download(current.id,"pdf"));
$("docx").onclick=run(()=>download(current.id,"docx"));
$("open").onclick=run(async()=>{if(!confirm("Open "+current.portal_url+"? Check that it is the correct employer."))return;await chrome.tabs.create({url:current.portal_url})});
// Single function shared by preview and fill. Exact reviewed target identities and origin must match.
function formAction(contact,expectedOrigin,approved){
 if(location.origin!==expectedOrigin)return {error:"Current page origin differs from approved employer portal."};
 const aliases={"first name":"first_name","given name":"first_name","last name":"last_name","family name":"last_name","email":"email","email address":"email","phone":"phone","phone number":"phone","mobile phone":"phone","city":"city","linkedin":"linkedin","linkedin profile":"linkedin","linkedin url":"linkedin","github":"github","github url":"github","website":"website","personal website":"website"};
 const clean=s=>s.toLowerCase().replace(/[\s*]+/g," ").trim().replace(/:$/,"");
 const candidates=[];
 for(const [index,el] of [...document.querySelectorAll("input")].entries()){
  if(el.disabled||el.readOnly||el.value||!el.getClientRects().length||!["text","email","tel","url"].includes(el.type))continue;
  const label=clean([...(el.labels||[])].map(x=>x.innerText).join(" ")||el.getAttribute("aria-label")||"");
  const key=aliases[label];if(!key||!contact[key])continue;
  candidates.push({index,label,key,value:contact[key],type:el.type,id:el.id,name:el.name,el});
 }
 const publicFields=candidates.map(({el,...x})=>x);
 if(approved===null)return {url:location.href,fields:publicFields};
 if(location.href!==approved.url||JSON.stringify(publicFields)!==JSON.stringify(approved.fields))return {error:"Form changed. Preview again before filling."};
 for(const x of candidates){Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,"value").set.call(x.el,x.value);x.el.dispatchEvent(new Event("input",{bubbles:true}));x.el.dispatchEvent(new Event("change",{bubbles:true}));}
 return {filled:candidates.length};
}
$("preview").onclick=run(async()=>{const fresh=await json("/jobs/"+current.id);if(fresh.state!=="APPROVED"||fresh.draft.id!==current.draft.id)throw Error("Application changed");const {tabId,value}=await inject(formAction,[fresh.draft.contact,new URL(fresh.portal_url).origin,null]);if(value.error)throw Error(value.error);plan={tabId,...value};$("fields").textContent=value.fields.map(f=>f.label+": "+f.value).join("\n")||"No supported empty fields found; fill manually.";$("fill").disabled=!value.fields.length;msg("Review exact values before autofill.")});
$("fill").onclick=run(async()=>{if(!plan)throw Error("Preview first");const t=await tab();if(t.id!==plan.tabId)throw Error("Tab changed");const fresh=await json("/jobs/"+current.id);if(fresh.state!=="APPROVED"||fresh.draft.id!==current.draft.id)throw Error("Draft changed");if(!confirm("Fill the reviewed contact fields on this page?"))return;const {value}=await inject(formAction,[fresh.draft.contact,new URL(fresh.portal_url).origin,{url:plan.url,fields:plan.fields}]);if(value.error)throw Error(value.error);plan=null;$("fill").disabled=true;msg("Filled "+value.filled+" fields. Inspect them and submit manually.")});
$("record").onclick=run(async()=>{if(!confirm("I actually submitted this application and received this confirmation."))return;await json("/jobs/"+current.id+"/receipt","POST",{draft_id:current.draft.id,receipt:$("receipt").value.trim(),url:""});await refresh(current.id);msg("Recorded user-attested submission. Not independently verified.")});
refresh().catch(e=>msg(e.message));
