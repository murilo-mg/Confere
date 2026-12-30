"use strict";
const $ = id => document.getElementById(id);
const statuses = [
  ["matched","Correspondente","#228262"],
  ["divergent","Divergente","#bc7123"],
  ["only_left","Só em A","#4b76a3"],
  ["only_right","Só em B","#7884b3"],
  ["duplicate","Duplicado","#8e5c9e"],
  ["invalid","Inválido","#b95558"]
];
const statusLabels = Object.fromEntries(statuses.map(([k,label])=>[k,label]));
const decisions = {acknowledged:"Ciente",investigate:"Em investigação",resolved_externally:"Resolvido externamente"};
const labels = {chave_repetida:"Chave repetida em uma ou nas duas fontes.",sem_par_direito:"Não foi encontrado par na fonte B.",sem_par_esquerdo:"Não foi encontrado par na fonte A.",campo_pendente:"Há campo pendente. Verifique os detalhes das regras."};
const number = value => new Intl.NumberFormat("pt-BR").format(value);
const state = {token:"",summary:null,status:"all",review:"all",query:"",page:1,listSeq:0,detailSeq:0,selected:null,leftPage:1,rightPage:1,historyPage:1,expected:null,busy:false,opener:null};
function el(tag,text,cls) {
  const node=document.createElement(tag);
  if(text!==undefined && text!==null) node.textContent=String(text);
  if(cls) node.className=cls;
  return node;
}
function text(id,value) { $(id).textContent=value; }
function notice(id,value) { const n=$(id);n.textContent=value||"";n.hidden=!value; }
function statusPill(status) {return el("span",statusLabels[status]||status,"status "+status);}
function decisionPill(d) {return el("span",decisions[d]||"Sem decisão","decision-pill"+(d?" "+d:""));}
function shortKey(key) {
  if(!key)return "Chave pendente";
  const chars=Array.from(key.join(" · "));
  return chars.length>140?chars.slice(0,140).join("")+"…":chars.join("");
}
function renderKeyParts(key){
  const nodes=(key||[]).map((part,index)=>{
    const box=el("div",null,"value-box");const value=el("strong",part);value.tabIndex=0;
    box.append(el("span","Componente "+(index+1)),value);return box;
  });
  $("key-parts").replaceChildren(...(nodes.length?nodes:[el("p","A chave não pôde ser confirmada.","muted")]));
}
function dateLabel(value) {
  const date=new Date(value);
  return Number.isNaN(date.getTime())?value:date.toLocaleString("pt-BR");
}
function fmtRef(rec) {
  return rec.sheet?rec.sheet+" · linha "+number(rec.row):
    "Registro "+number(rec.row)+" · linha"+(rec.line_start!==rec.line_end?"s ":" ")+
    number(rec.line_start)+(rec.line_end!==rec.line_start?"–"+number(rec.line_end):"");
}
function tokenFromLocation(){
  const fragment=new URLSearchParams(location.hash.slice(1));
  let token=fragment.get("token");
  if(token){
    try{sessionStorage.setItem("confere-session",token);}catch(_){}
    history.replaceState(null,"",location.pathname);
  }else{
    try{token=sessionStorage.getItem("confere-session");}catch(_){}
  }
  return token||"";
}
async function api(path,options={}){
  const headers={"X-Confere-Token":state.token,...options.headers};
  const response=await fetch(path,{...options,headers,cache:"no-store",credentials:"same-origin"});
  if(!response.ok){
    let detail="Não foi possível concluir a operação local.";
    try{const data=await response.json();if(typeof data.detail==="string") detail=data.detail;}catch(_){}
    if(response.status===401) detail="Sessão encerrada ou inválida. Abra o endereço exibido no terminal.";
    const err=new Error(detail);err.status=response.status;throw err;
  }
  return response;
}
async function getJson(path,options){return (await api(path,options)).json();}
function drawComposition(){
  const data=state.summary;if(!data) return;
  const wrapper=$("composition");
  let canvas=wrapper.querySelector("canvas");
  if(!canvas){canvas=el("canvas");canvas.setAttribute("aria-hidden","true");wrapper.replaceChildren(canvas);}
  const width=Math.max(1,wrapper.clientWidth),height=Math.max(1,wrapper.clientHeight);
  const ratio=window.devicePixelRatio||1;
  canvas.width=Math.round(width*ratio); canvas.height=Math.round(height*ratio);
  const ctx=canvas.getContext("2d");
  ctx.scale(ratio,ratio);ctx.clearRect(0,0,width,height);
  const total=data.result_groups;
  if(total){
    let x=0;
    for(const [key,,color] of statuses){
      const w=width*(data.groups_by_status[key]||0)/total;
      ctx.fillStyle=color;ctx.fillRect(x,0,w,height);x+=w;
    }
  }
  wrapper.setAttribute("aria-label",statuses.map(([k,l])=>l+": "+number(data.groups_by_status[k])).join("; "));
}
function renderSummary(){
  const d=state.summary;
  text("profile-heading",d.profile_name+" · Perfil v"+d.profile_version);
  text("session-mode",(d.demo?"Demonstração · ":"")+(d.persistent?"Histórico local salvo":"Histórico temporário"));
  text("count-groups",number(d.result_groups));text("records-foot",number(d.input_rows_left+d.input_rows_right)+" registros nas duas fontes");
  const matched=d.groups_by_status.matched, divergent=d.groups_by_status.divergent;
  text("count-matched",number(matched));text("matched-foot",(d.result_groups?Math.round(matched*100/d.result_groups):0)+"% dos grupos");
  text("count-divergent",number(divergent));text("count-other",number(d.pending_groups-divergent));
  text("review-count",number(d.pending_with_decision));text("review-total","de "+number(d.pending_groups)+" com decisão");
  $("review-progress").max=Math.max(1,d.pending_groups);$("review-progress").value=d.pending_groups?d.pending_with_decision:1;
  text("review-foot",number(d.pending_groups-d.pending_with_decision)+" sem decisão · "+number(d.investigating_groups)+" em investigação");
  $("focus-queue").disabled=false;$("export").disabled=false;
  $("legend").replaceChildren(...statuses.map(([key,label])=>{
    const n=el("div",null,"legend-item");n.append(el("span",null,"legend-dot "+key+"-bg"),el("span",label),el("strong",number(d.groups_by_status[key])));return n;
  }));
  drawComposition();
  const sources=[["A",d.left,d.input_rows_left],["B",d.right,d.input_rows_right]];
  $("sources").replaceChildren(...sources.map(([side,s,count])=>{
    const card=el("article",null,"source source-"+side.toLowerCase());
    const info=el("div",null,"source-info");
    const hash=el("small",s.format.toUpperCase()+" · SHA-256 "+s.sha256.slice(0,12)+"…");hash.title=s.sha256;
    info.append(el("strong",s.filename),hash);
    card.append(el("span",side,"source-letter"),info,el("span",number(count)+" linhas","source-count"));return card;
  }));
  const entries=Object.entries(d.decimal_totals||{});
  $("totals").hidden=entries.length===0;
  $("totals-content").replaceChildren(...entries.map(([rule,t])=>{
    const row=el("div",null,"totals-row");
    for(const [label,value] of [["Regra",rule],["Fonte A",t.left],["Fonte B",t.right],["B − A",t.difference],["Incluídos",number(t.included_pairs)+" pares"]]){
      const cell=el("div");cell.append(el("span",label),el("strong",value));row.append(cell);
    }
    const note=el("p","Não inclui "+number(t.excluded_invalid_pairs)+" par(es) inválido(s). Não é saldo total das fontes.","muted");
    const box=el("div");box.append(row,note);return box;
  }));
  renderTabs();
}
function renderTabs(){
  const counts=state.summary?.groups_by_status||{};
  const data=[["all","Todos",state.summary?.result_groups||0],["pending","Pendências",state.summary?.pending_groups||0],...statuses.map(([k,l])=>[k,l,counts[k]||0])];
  $("status-tabs").replaceChildren(...data.map(([key,label,count])=>{
    const b=el("button",label,"tab");b.type="button";b.setAttribute("aria-pressed",String(state.status===key));
    b.append(el("span",number(count),"tab-count"));b.addEventListener("click",()=>setStatus(key));return b;
  }));
}
function setStatus(status){
  state.status=status;state.page=1;
  // Atualizar aria sem recriar o botão focado.
  [...$("status-tabs").children].forEach((button,i)=>button.setAttribute("aria-pressed",String(["all","pending",...statuses.map(s=>s[0])][i]===status)));
  loadList();
}
async function refreshSummary(){
  state.summary=await getJson("/api/summary");renderSummary();
}
function renderList(data){
  state.page=data.page;
  text("result-counter",number(data.total)+" grupos");
  const empty=data.total===0;
  $("table-scroll").hidden=empty;
  $("table-message").hidden=!empty;
  text("table-message",empty?"Nenhum grupo corresponde aos filtros. Tente limpar a busca.":"");
  $("rows").replaceChildren(...data.items.map(item=>{
    const tr=el("tr"), key=el("td",null,"key-cell");
    key.append(el("strong",shortKey(item.key)),el("small",item.result_id));
    const status=el("td");status.append(statusPill(item.status));
    const checks=el("td",item.check_count?number(item.failed_checks)+"/"+number(item.check_count)+" fora ou pend.":"—","checks-count");
    const review=el("td");review.append(decisionPill(item.decision));
    const action=el("td"),button=el("button","→","row-open");
    button.dataset.group=item.result_id;
    button.type="button";button.setAttribute("aria-label","Abrir grupo "+item.result_id);
    button.addEventListener("click",()=>openDetail(item.result_id,button));action.append(button);
    tr.append(key,status,el("td",number(item.left_count)),el("td",number(item.right_count)),checks,review,action);
    return tr;
  }));
  const maxPage=Math.max(1,Math.ceil(data.total/data.page_size));
  text("page-range",empty?"0 grupos":number((data.page-1)*data.page_size+1)+"–"+number(Math.min(data.page*data.page_size,data.total))+" de "+number(data.total));
  text("page-number","Página "+number(data.page)+" de "+number(maxPage));
  $("previous").disabled=data.page<=1;$("next").disabled=data.page>=maxPage;
}
async function loadList(){
  const seq=++state.listSeq;
  const q=new URLSearchParams({status:state.status,review:state.review,q:state.query,page:String(state.page)});
  $("previous").disabled=true;$("next").disabled=true;
  try{
    const data=await getJson("/api/results?"+q);
    if(seq===state.listSeq) renderList(data);
  }catch(error){
    if(seq!==state.listSeq)return;
    $("table-scroll").hidden=true;$("table-message").hidden=false;text("table-message",error.message);
  }
}
function renderChecks(d){
  $("checks").replaceChildren(...(d.checks.length?d.checks.map(check=>{
    const card=el("article",null,"check-card"),head=el("div",null,"check-head");
    head.append(el("strong",check.rule_id),statusPill(check.status));card.append(head);
    const grid=el("div",null,"compare-grid");
    for(const [side,value,ref] of [["Fonte A",check.value_left,check.left],["Fonte B",check.value_right,check.right]]){
      const box=el("div",null,"value-box");
      const valueNode=el("strong",value??"Pendente");valueNode.tabIndex=0;
      box.append(el("span",side),valueNode,el("small",fmtRef(ref.record)+" · col. "+ref.column));grid.append(box);
    }
    card.append(grid);
    const difference=check.difference!==null?check.difference:check.difference_days!==null?check.difference_days+" dia(s)":null;
    if(difference!==null)card.append(el("p","Diferença B − A: "+difference,"delta"));
    if(check.reason) card.append(el("p",check.reason,"check-reason"));
    return card;
  }):[el("p","Não houve pareamento inequívoco de campos neste grupo.","muted")]));
}
function pagination(data,change){
  const wrap=el("div",null,"mini-pagination"),prev=el("button","←","button page-button"),next=el("button","→","button page-button");
  const max=Math.max(1,Math.ceil(data.total/data.page_size));
  prev.type=next.type="button";prev.disabled=data.page<=1;next.disabled=data.page>=max;
  prev.setAttribute("aria-label","Página anterior");next.setAttribute("aria-label","Próxima página");
  prev.onclick=()=>change(data.page-1);next.onclick=()=>change(data.page+1);
  wrap.append(prev,el("span","Página "+data.page+" de "+max),next);return wrap;
}
function renderReferences(id,label,refs,change){
  const card=el("article",null,"ref-card");card.append(el("h4",label+" · "+number(refs.total)+" registros"));
  const list=el("ul",null,"ref-list");
  if(!refs.items.length)list.append(el("li","Sem par nesta fonte."));
  for(const ref of refs.items){
    const li=el("li",fmtRef(ref));li.append(el("small","Colunas de evidência: "+ref.columns.join(", ")));list.append(li);
  }
  card.append(list);if(refs.total>refs.page_size)card.append(pagination(refs,change));$(id).replaceChildren(card);
}
function renderHistory(data){
  const container=$("history");container.replaceChildren();
  if(!data.items.length){container.append(el("p","Nenhuma decisão registrada.","muted"));return;}
  for(const event of data.items){
    const item=el("article",null,"history-item");
    item.append(decisionPill(event.decision),el("small",dateLabel(event.created_at)));
    if(event.note)item.append(el("p",event.note));container.append(item);
  }
  if(data.total>data.page_size)container.append(pagination(data,page=>{state.historyPage=page;loadDetail(false);}));
}
async function loadDetail(resetForm){
  const seq=++state.detailSeq,id=state.selected;
  if(!id)return;
  const params=new URLSearchParams({left_page:state.leftPage,right_page:state.rightPage,history_page:state.historyPage});
  try{
    const d=await getJson("/api/results/"+encodeURIComponent(id)+"?"+params);
    if(seq!==state.detailSeq||state.selected!==id)return;
    text("detail-title",shortKey(d.key));$("detail-status").replaceChildren(statusPill(d.status),el("span"," · "+d.result_id,"muted"));
    $("detail-reason").hidden=!d.reason;text("detail-reason",labels[d.reason]||d.reason||"");
    renderKeyParts(d.key);
    renderChecks(d);
    renderReferences("refs-left","Fonte A",d.left_refs,page=>{state.leftPage=page;loadDetail(false);});
    renderReferences("refs-right","Fonte B",d.right_refs,page=>{state.rightPage=page;loadDetail(false);});
    renderHistory(d.history);
    const latest=d.latest_review;
    text("latest-review",latest?"Última decisão: "+decisions[latest.decision]+" · "+dateLabel(latest.created_at):"Ainda não revisado.");
    if(resetForm){
      state.expected=latest?.review_id||null;
      $("decision").value=latest?.decision||"";$("note").value="";
      text("review-message","");
    }
    $("detail-loading").hidden=true;$("detail-content").hidden=false;notice("detail-error","");
  }catch(error){
    if(seq!==state.detailSeq)return;
    notice("detail-error",error.message);$("detail-loading").hidden=true;
  }
}
function openDetail(id,opener){
  state.opener=opener;state.selected=id;state.leftPage=state.rightPage=state.historyPage=1;
  $("detail-content").hidden=true;$("detail-loading").hidden=false;
  text("detail-title","Grupo "+id);$("detail-status").replaceChildren();notice("detail-error","");
  if(!$("detail").open)$("detail").showModal();
  $("close-detail").focus();
  loadDetail(true);
}
$("close-detail").addEventListener("click",()=>$("detail").close());
$("detail").addEventListener("close",()=>{
  state.selected=null;state.detailSeq++;
  const opener=[...$("rows").querySelectorAll(".row-open")].find(
    button=>button.dataset.group===state.opener?.dataset.group
  );
  (opener||$("query")).focus();
});
$("reload-detail").onclick=()=>{state.historyPage=state.leftPage=state.rightPage=1;loadDetail(true);};
$("review-form").addEventListener("submit",async event=>{
  event.preventDefault();if(state.busy||!state.selected)return;
  state.busy=true;$("save-review").disabled=true;text("review-message","Salvando…");
  const id=state.selected;
  try{
    await getJson("/api/results/"+encodeURIComponent(id)+"/review",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({
      decision:$("decision").value,note:$("note").value||null,expected_review_id:state.expected
    })});
    if(state.selected===id){state.historyPage=1;await loadDetail(true);text("review-message","Decisão registrada.");}
    try{await refreshSummary();await loadList();}catch(error){notice("global-error",error.message);}
  }catch(error){if(state.selected===id)text("review-message",error.message);}
  finally{state.busy=false;$("save-review").disabled=false;}
});
let searchTimer;
$("query").addEventListener("input",()=>{
  clearTimeout(searchTimer);searchTimer=setTimeout(()=>{state.query=$("query").value;state.page=1;loadList();},180);
});
$("filters").addEventListener("submit",event=>{event.preventDefault();clearTimeout(searchTimer);state.query=$("query").value;state.page=1;loadList();});
$("review-filter").addEventListener("change",()=>{state.review=$("review-filter").value;state.page=1;loadList();});
$("reset").onclick=()=>{clearTimeout(searchTimer);state.review="all";state.query="";$("query").value="";$("review-filter").value="all";setStatus("all");};
$("focus-queue").onclick=()=>{
  clearTimeout(searchTimer);state.review="unreviewed";state.query="";$("query").value="";$("review-filter").value="unreviewed";setStatus("pending");
  $("results").scrollIntoView({block:"start"});$("query").focus();
};
$("previous").onclick=()=>{state.page=Math.max(1,state.page-1);loadList();};
$("next").onclick=()=>{state.page++;loadList();};
$("export").onclick=async()=>{
  const b=$("export");b.disabled=true;b.textContent="Preparando XLSX…";
  try{
    const response=await api("/api/export"),blob=await response.blob(),url=URL.createObjectURL(blob);
    const a=el("a");a.href=url;a.download="confere-relatorio.xlsx";document.body.append(a);a.click();a.remove();
    setTimeout(()=>URL.revokeObjectURL(url),1000);
  }catch(error){notice("global-error",error.message);}
  finally{b.disabled=false;b.textContent="↓ Exportar XLSX";}
};
document.querySelectorAll(".rail-item").forEach(link=>{
  link.addEventListener("click",()=>{
    for(const other of document.querySelectorAll(".rail-item")){
      other.classList.toggle("active",other===link);
      if(other===link)other.setAttribute("aria-current","location");else other.removeAttribute("aria-current");
    }
  });
});
window.addEventListener("resize",drawComposition);
async function init(){
  state.token=tokenFromLocation();
  if(!state.token){notice("global-error","Abra o endereço completo exibido no terminal para acessar a sessão local.");text("table-message","Sessão não iniciada.");return;}
  try{await refreshSummary();await loadList();}
  catch(error){notice("global-error",error.message);text("table-message","Sessão indisponível.");}
}
init();
