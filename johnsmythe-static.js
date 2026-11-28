"use strict";
(() => {
 const input=document.getElementById("question");
 const form=document.getElementById("researchForm");
 const select=document.getElementById("suggestedQuestion");
 const intro=document.getElementById("intro");
 const brief=document.getElementById("brief");
 const short=document.getElementById("shortFindings");
 const sources=document.getElementById("sources");
 const status=document.getElementById("status");
 const findings=document.getElementById("findings");
 const guidance=document.getElementById("researchGuidance");
 const questionMax=500;
 const listings=[
  {name:"UK legislation",domain:"legislation.gov.uk",detail:"Acts, regulations and their official text"},
  {name:"GOV.UK",domain:"gov.uk",detail:"Government explanations and public guidance"},
  {name:"UK Parliament",domain:"parliament.uk",detail:"Parliamentary material and questions"},
  {name:"Hansard",domain:"hansard.parliament.uk",detail:"What was said in Parliament"},
  {name:"Office for National Statistics",domain:"ons.gov.uk",detail:"National data and published statistics"},
  {name:"The National Archives",domain:"nationalarchives.gov.uk",detail:"Historical government records"}
 ];
 function linkFor(domain,q){return "https://www.google.com/search?q="+encodeURIComponent("site:"+domain+" "+q);}
 function heading(tag,value){const e=document.createElement(tag);e.textContent=value;return e;}
 function appendLink(container,text,url,description){
   const row=document.createElement("div");row.className="source";
   const a=document.createElement("a");a.href=url;a.target="_blank";a.rel="noopener noreferrer";a.textContent=text+" ↗";
   row.append(a);
   if(description){const p=heading("p",description);p.className="source-description";row.append(p);}
   container.append(row);
 }
 function chooseDomains(q){
   const t=q.toLowerCase();
   let order=listings;
   if(/right|law|legal|tenant|harass|police|employment|consumer|benefit|council|rent|evict|complaint|discriminat/.test(t))
     order=[listings[0],listings[1],listings[2],listings[3],listings[4],listings[5]];
   else if(/data|statistic|number|rate|population|percentage/.test(t))
     order=[listings[4],listings[1],listings[2],listings[0],listings[3],listings[5]];
   return order;
 }
 function update(q){
   const query=q.trim().replace(/\s+/g," ").slice(0,questionMax);
   if(!query){input.focus();return;}
   document.getElementById("reportTitle").textContent="Official sources for your question";
   intro.textContent="Question: "+query;
   brief.classList.remove("hidden");sources.replaceChildren();short.replaceChildren();findings.replaceChildren();guidance.replaceChildren();
   status.textContent="Source links ready · Evidence not assessed";
   short.append(heading("h3","Quick conclusion"));
   const bullets=document.createElement("ul");
   ["Searches have been prepared for official UK websites.","No legal conclusion or factual verdict has been verified.","Open the original records and check dates, jurisdiction and current status."].forEach(x=>bullets.append(heading("li",x)));
   short.append(bullets);
   const note=heading("p","Status: Not verified. These are source searches, not automatically retrieved evidence. An absent result does not prove a claim false.");
   note.className="notice";short.append(note);
   const preferred=chooseDomains(query);
   preferred.forEach(item=>appendLink(sources,"Search "+item.name,linkFor(item.domain,query),item.detail));
   findings.append(heading("h3","How to assess the results"));
   const checks=document.createElement("ol");
   ["Prefer the original government or statutory publication.","Check the publication date and whether legislation has changed.","Compare more than one relevant source before reaching a conclusion."].forEach(x=>checks.append(heading("li",x)));
   findings.append(checks);
   document.getElementById("researchResults")?.scrollIntoView({behavior:"smooth",block:"start"});
 }
 form?.addEventListener("submit",e=>{e.preventDefault();update(input.value);});
 select?.addEventListener("change",()=>{if(select.value){input.value=select.value;input.focus();}});
 const params=new URLSearchParams(location.search);
 if(params.get("q")){input.value=params.get("q").slice(0,questionMax);update(input.value);}
})();
