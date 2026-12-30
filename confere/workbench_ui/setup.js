"use strict";
const $ = id => document.getElementById(id);
const fragment = new URLSearchParams(location.hash.slice(1));
let token = fragment.get("token");
try {
  if (token) sessionStorage.setItem("confere-session",token);
  else token = sessionStorage.getItem("confere-session");
} catch (_) {}
if (fragment.has("token")) history.replaceState(null,"",location.pathname);
let busy=false, timer, rendered=false, revision=0;
const names={
 idle:["Pronto para preparar","Valide as fontes sem exibir os valores das células."],
 preparing:["Validando fontes","Aguarde a leitura e a verificação das regiões."],
 prepared:["Confira a preparação","Revise os cabeçalhos e confirme as regras abaixo."],
 comparing:["Conferência em execução","O motor está processando os arquivos em um processo separado."],
 finalizing:["Validando a saída","Conferindo as evidências antes de liberar a revisão."],
 ready:["Conferência concluída","O manifesto foi validado. Abra os resultados para revisar e exportar."],
 failed:["Execução recusada","Nenhum resultado desta execução foi publicado. Encerre a sessão e verifique as fontes."],
 cancelled:["Execução cancelada","Nenhum resultado foi liberado. Encerre a sessão para começar outra."]
};
const errors={file_limit:"Uma fonte excede o limite de tamanho configurado.",preview_changed:"A prévia mudou. Reinicie a sessão e valide as fontes novamente.",source_changed:"Um arquivo ou o perfil mudou após a confirmação.",timeout:"O processo excedeu o prazo de 60 segundos.",compare_limit:"As regiões excedem o limite do motor.",worker_failed:"O processo foi interrompido ou encontrou uma entrada inválida.",
 header_changed:"O título da coluna difere do perfil. Confira a ordem, a grafia e a linha de cabeçalho.",
 header_missing:"O cabeçalho não foi encontrado. Verifique a linha inicial do perfil.",
 header_invalid:"Há um título vazio ou não textual. Confira a linha e a coluna indicadas.",
 region:"A região ultrapassa os dados disponíveis. Confira o separador, as linhas e as colunas do perfil.",
 sheet:"A aba do perfil não existe. Confira o nome exato da aba ou selecione outro perfil.",
 sheet_hidden:"A aba está oculta. Selecione uma aba visível no perfil.",
 csv_width:"O registro tem um número de campos diferente do cabeçalho. Confira separadores e aspas.",
 csv_encoding:"A codificação não corresponde ao perfil. Confira UTF-8 ou Windows-1252.",
 csv_bom:"O CSV contém marca de início. Selecione utf-8-sig no perfil.",
 format_mismatch:"Confira se o tipo do arquivo corresponde ao perfil e à extensão.",
 source_io:"Não foi possível ler o arquivo. Confira o acesso e selecione o original local.",
 visibility_region:"Confira as linhas ou colunas ocultas e os filtros na região selecionada."
};
function problem(data){
 const pos=data.position||{}, parts=[];
 if(pos.side)parts.push(pos.side==="left"?"Fonte A":"Fonte B");
 if(pos.row)parts.push((data.error==="csv_width"?"registro ":"linha ")+pos.row);
 if(pos.column)parts.push("coluna "+pos.column);
 parts.push(errors[data.error]||"Verifique o perfil e a entrada ("+data.error+").");
 return parts.join(" · ");
}
function confirmed(){
 return $("confirm").checked && ($("identical").hidden || $("confirm-identical").checked);
}
function node(tag,value){const n=document.createElement(tag);if(value!==undefined)n.textContent=value;return n;}
async function request(path,method="GET"){
 const headers={"X-Confere-Token":token||""};
 if(path==="/api/workbench/compare" && !$("identical").hidden && $("confirm-identical").checked){
   headers["X-Confere-Confirm-Identical"]="yes";
 }
 const response=await fetch(path,{method,headers,cache:"no-store"});
 if(!response.ok)throw Error(response.status===401?"Sessão inválida. Abra o endereço completo do terminal.":"Operação local indisponível.");
 return response.json();
}
function describeLayout(layout,side){
 const dialect=layout.csv ? " · "+layout.csv.encoding+" · delimitador "+(layout.csv.delimiter==="\t"?"TAB":layout.csv.delimiter):"";
 return (layout.sheet||"CSV")+" · cabeçalho linha "+layout.header_row+" · linhas "+(side.input_rows?layout.first_data_row+"–"+(layout.last_data_row??(layout.first_data_row+side.input_rows-1)):"sem registros")+" · colunas "+layout.first_column+"–"+layout.last_column+dialect;
}
function renderReport(report){
 if(rendered)return;rendered=true;
 const p=report.profile;
 $("profile").textContent=p.name+" · v"+p.version;
 $("profile-sha").textContent="SHA-256 do perfil: "+report.profile_sha256;
 for(const [key,label] of [["left","A"],["right","B"]]){
   const data=report[key], card=node("article");card.className="source";
   card.append(node("h3","Fonte "+label+" · "+data.source.filename),node("p",describeLayout(p[key],data)));
   const used=new Set([...p.keys,...p.comparisons].map(rule=>rule[key].index));
   const ignored=[];
   for(let c=p[key].first_column;c<=p[key].last_column;c++)if(!used.has(c))ignored.push(c);
   card.append(node("p","Colunas usadas: "+[...used].sort((a,b)=>a-b).join(", ")),
               node("p","Ignoradas na região: "+(ignored.join(", ")||"nenhuma")));
   const dl=node("dl");
   for(const [name,value] of [["Registros",data.input_rows],["Chaves válidas",data.rows_with_valid_key],["Linhas prontas",data.rows_ready],["Linhas pendentes",data.rows_pending]])dl.append(node("dt",name),node("dd",String(value)));
   const hash=node("code","SHA-256 "+data.source.sha256);hash.className="hash";card.append(dl,hash);$("sources").append(card);
 }
 let i=0;
 for(const rule of [...p.keys,...p.comparisons]){
   const key=!rule.kind;const tr=node("tr");
   const normalization=(rule.trim?" · remove espaços externos":"")+(rule.casefold?" · ignora caixa":"");
   const criteria=(key?"Chave exata":rule.kind==="decimal"?"Decimal · tolerância "+rule.absolute_tolerance+" · A: "+rule.decimal_locale+" · B: "+(rule.decimal_locale_right||rule.decimal_locale):rule.kind==="date"?"Data · tolerância "+rule.tolerance_days+" dias · A: "+rule.date_format+" · B: "+(rule.date_format_right||rule.date_format):"Texto · igualdade")+normalization;
   for(const value of [key?"Chave "+(++i):rule.rule_id,rule.left.index+" · "+rule.left.header,rule.right.index+" · "+rule.right.header,criteria])tr.append(node("td",value));
   $("rules").append(tr);
 }
}
function render(data){
 const state=data.state, active=["preparing","comparing","finalizing"].includes(state);
 const [title,message]=names[state]||["Estado desconhecido","Reabra a sessão."];
 $("state-title").textContent=title;$("message").textContent=message;
 $("prepare").hidden=state!=="idle";$("cancel").hidden=!["preparing","comparing"].includes(state);$("cancel").disabled=busy;
 const report=data.report;$("report").hidden=!report||state==="ready";if(report)renderReport(report);
 $("identical").hidden=state!=="prepared"||!report||report.left.source.sha256!==report.right.source.sha256;
 $("confirmation").hidden=state!=="prepared";$("compare").hidden=state!=="prepared";$("compare").disabled=busy||!confirmed();
 $("review").hidden=state!=="ready";
 $("retention").textContent=data.keep?"Retenção local: limpeza na primeira abertura da ferramenta após 24 h da criação.":"Resultado temporário: removido quando a sessão é encerrada normalmente.";
 const step=state==="ready"?3:report?2:1;
 for(let i=1;i<=3;i++){const e=$("step"+i);if(i===step)e.setAttribute("aria-current","step");else e.removeAttribute("aria-current");}
 $("error").hidden=!data.error;$("error").textContent=data.error?problem(data):"";
 $("retry").hidden=true;clearTimeout(timer);if(active)timer=setTimeout(refresh,450);
}
function fail(error){$("retry").hidden=false;$("error").textContent=error.message;$("error").hidden=false;clearTimeout(timer);}
async function refresh(){
 const current=++revision;
 try{
   const data=await request("/api/workbench");
   if(current===revision)render(data);
 }catch(error){if(current===revision)fail(error);}
}
async function operate(action){
 if(busy)return;revision++;busy=true;$("prepare").disabled=true;$("compare").disabled=true;$("cancel").disabled=true;
 clearTimeout(timer);
 try{const result=await request("/api/workbench/"+action,"POST");busy=false;render(result);}
 catch(error){busy=false;fail(error);$("prepare").disabled=false;$("compare").disabled=!confirmed();$("cancel").disabled=false;timer=setTimeout(refresh,700);}
}
$("retry").addEventListener("click",()=>{if(!busy)refresh();});
$("prepare").addEventListener("click",()=>operate("prepare"));
$("compare").addEventListener("click",()=>operate("compare"));
$("cancel").addEventListener("click",()=>operate("cancel"));
for(const id of ["confirm","confirm-identical"])$(id).addEventListener("change",()=>{$("compare").disabled=busy||!confirmed();});
refresh();
