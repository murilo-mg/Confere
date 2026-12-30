// Testa a lógica da prévia sem porta local. O ensaio com Chromium cobre o DOM real.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { runInNewContext } from "node:vm";

const src=readFileSync("confere/workbench_ui/setup.js","utf8");
const html=readFileSync("confere/workbench_ui/index.html","utf8");
function element(){
  return {children:[],checked:false,hidden:false,
    append(...items){this.children.push(...items);},
    addEventListener(event,cb){this[event]=cb;},
    setAttribute(){},removeAttribute(){}};
}

async function preview(same){
  const nodes=Object.fromEntries([...html.matchAll(/ id="([^"]+)"/g)].map(m=>[m[1],element()]));
  const profile=JSON.parse(readFileSync("examples/pedidos_notas/profile.json","utf8"));
  for(const layout of [profile.left,profile.right]){
    Object.assign(layout,{header_row:1,first_data_row:2,first_column:1});
  }
  const report={profile,profile_sha256:"test",left:{source:{filename:"a.csv",sha256:"1"}},
    right:{source:{filename:"b.csv",sha256:same?"1":"2"}}};
  const requests=[];
  const context={URLSearchParams,location:{hash:""},clearTimeout,
    document:{getElementById:id=>nodes[id],createElement:element},
    fetch:async(path,opts)=>{
      requests.push({path,opts});
      return {ok:true,json:async()=>({state:"prepared",report})};
    }};
  runInNewContext(src,context);
  await new Promise(resolve=>setImmediate(resolve));
  return {nodes,context,requests};
}

for(const same of [true,false]){
  test(same?"cópias exigem autorização adicional":"fontes diferentes",async()=>{
    const {nodes,requests}=await preview(same);
    assert.equal(nodes.compare.disabled,true);
    assert.equal(nodes.identical.hidden,!same);
    assert.equal(nodes.sources.children.length,2);
    for(const card of nodes.sources.children){
      assert.ok(card.children.some(n=>n.textContent==="Ignoradas na região: 3"));
    }
    nodes.confirm.checked=true;
    nodes.confirm.change();
    assert.equal(nodes.compare.disabled,same);
    if(same){
      nodes["confirm-identical"].checked=true;
      nodes["confirm-identical"].change();
    }
    assert.equal(nodes.compare.disabled,false);
    await nodes.compare.click();
    assert.equal(requests[1].path,"/api/workbench/compare");
    assert.equal(requests[1].opts.headers["X-Confere-Confirm-Identical"],same?"yes":undefined);
  });
}

test("erro de cabeçalho e posição sem conteúdo da célula",async()=>{
  const {context,nodes}=await preview(false);
  context.render({state:"failed",error:"header_changed",position:{side:"right",row:3,column:2}});
  assert.match(nodes.error.textContent,/Fonte B · linha 3 · coluna 2/);
  assert.equal(nodes.compare.hidden,true);
});
