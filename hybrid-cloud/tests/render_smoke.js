// Source-level rendering smoke test; no browser or layout claim.
const vm=require("node:vm"),fs=require("node:fs"),assert=require("node:assert/strict");
const make=()=>({className:"",textContent:"",innerHTML:"",classList:{toggle(){}},open:false});
const elements={};
const fixture={demo:true,targets:[{id:"local-1",name:"Local <VM>",type:"private",platform:"VirtualBox",host:"192.168.56.102",app_host:"192.168.56.102",runtime:"docker"},{id:"azure-1",name:"Azure VM",type:"public",platform:"Azure VM",host:"203.0.113.10",app_host:"203.0.113.10",runtime:"docker"}],deployments:[{id:"fake",mode:"hybrid",name:"Sample",targets:["local-1","azure-1"],status:"SUCCESS",created_at:"2026-12-14T00:00:00Z"}]};
const sandbox={document:{querySelector:s=>elements[s]??=(make()),querySelectorAll:()=>[],addEventListener(){}},fetch:async()=>({ok:true,json:async()=>fixture}),setInterval(){},console,confirm:()=>true};
vm.createContext(sandbox);
vm.runInContext(fs.readFileSync("portal/static/app.js","utf8"),sandbox);
vm.runInContext("state.data="+JSON.stringify(fixture)+"; state.firewallTarget='local-1'; render()",sandbox);
assert.match(elements["#page"].innerHTML,/Hybrid infrastructure/);
for (const p of ["deploy","infra","pipelines","firewall"]) {
 vm.runInContext("state.page="+JSON.stringify(p)+";render()",sandbox);
 assert.ok(elements["#page"].innerHTML.includes("<h1>"),p);
}
vm.runInContext("state.page='infra';render()",sandbox);
assert.match(elements["#page"].innerHTML,/Local &lt;VM&gt;/);
console.log("All five views rendered from fixture in JS VM; HTML escaping checked.");
