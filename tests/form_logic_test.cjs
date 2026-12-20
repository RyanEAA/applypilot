// Isolated DOM mocks exercising the exact content function; no browser claim.
const fs=require("node:fs"),assert=require("node:assert/strict"),vm=require("node:vm");
const source=fs.readFileSync("extension/popup.js","utf8");
const fn=source.slice(source.indexOf("function formAction("),source.indexOf('$("preview").onclick'));
class Input {
 constructor(label,type="text",value="",visible=true){Object.assign(this,{labels:[{innerText:label}],type,id:label,name:label,disabled:false,readOnly:false,visible,_value:value,events:[]})}
 get value(){return this._value}set value(v){this._value=v}
 getClientRects(){return this.visible?[{}]:[]}
 getAttribute(){return null}dispatchEvent(e){this.events.push(e.type)}
}
const fields=[new Input("First name"),new Input("Email address","email"),new Input("Password","password"),new Input("Last name","text","Old"),new Input("Work authorization"),new Input("Social security number"),new Input("Phone","tel","",false)];
const context={document:{querySelectorAll:()=>fields},location:{origin:"https://fixture.example",href:"https://fixture.example/apply"},HTMLInputElement:Input,Event:class{constructor(type){this.type=type}}};
vm.createContext(context);vm.runInContext(fn,context);
const c={first_name:"Example",last_name:"New",email:"test@example.com",phone:"123"};
const preview=context.formAction(c,"https://fixture.example",null);
assert.equal(preview.fields.length,2);assert.equal(fields[0].value,"");
assert.ok(context.formAction(c,"https://wrong.example",null).error);
fields[0].value="Changed";assert.ok(context.formAction(c,"https://fixture.example",preview).error);
fields[0].value="";assert.equal(context.formAction(c,"https://fixture.example",preview).filled,2);
assert.equal(fields[0].value,"Example");assert.equal(fields[1].value,"test@example.com");assert.equal(fields[3].value,"Old");
for(const i of [2,4,5,6])assert.equal(fields[i].value,"");
assert.deepEqual(fields[0].events,["input","change"]);console.log("Form logic PASS (isolated DOM mocks): exact labels, origin, stale plan, no overwrite, sensitive fields skipped.");
