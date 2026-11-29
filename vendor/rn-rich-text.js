/* Safe presentation-only MathML and Markdown subset. */
(function(){
"use strict";
const SKIP="script,style,textarea,input,select,option,code,pre,svg,math,.rn-math,.rn-math-error,[contenteditable=true],[data-rn-raw],[data-rn-processed=\"1\"]";
const tick=String.fromCharCode(96), MAX=4000;
function escaped(s,i){let n=0;while(i>0&&s[--i]==="\\")n++;return n%2===1;}
function scan(input){
 const s=String(input??""),parts=[];let cursor=0,i=0;
 const flush=end=>{if(end>cursor)parts.push({kind:"text",raw:s.slice(cursor,end)});};
 while(i<s.length){
   if(s[i]===tick&&!escaped(s,i)){
     let j=i;while(s[j]===tick)j++;const mark=s.slice(i,j),end=s.indexOf(mark,j);
     if(end>=0){flush(i);parts.push({kind:"code",raw:s.slice(i,end+mark.length),value:s.slice(j,end),block:mark.length>=3});i=end+mark.length;cursor=i;continue;}
     if(mark.length>=3){flush(i);parts.push({kind:"code",raw:s.slice(i),value:s.slice(j),block:true,unclosed:true});cursor=s.length;i=s.length;break;}
   }
   let open="",close="",display=false;
   if(!escaped(s,i)){
     if(s.startsWith("$$",i)){open=close="$$";display=true;}
     else if(s.startsWith("\\[",i)){open="\\[";close="\\]";display=true;}
     else if(s.startsWith("\\(",i)){open="\\(";close="\\)";}
     else if(s[i]==="$"&&s[i-1]!=="$"&&s[i+1]&&!/\s|\$/.test(s[i+1])){open=close="$";}
   }
   if(!open){i++;continue;}
   const start=i+open.length;let end=start,found=false;
   while(end<s.length&&end-start<=MAX){
     if(!display&&s[end]==="\n")break;
     // A single-dollar candidate must not cross a Markdown code delimiter.
     if(open==="$"&&s[end]===tick&&!escaped(s,end))break;
     if(s.startsWith(close,end)&&!escaped(s,end)){
       if(close==="$"&&(s[end-1]==="$"||s[end+1]==="$"||/\s/.test(s[end-1]||"")||/[0-9]/.test(s[end+1]||"")))break;
       found=end>start;break;
     }
     end++;
   }
   if(found){
     const tex=s.slice(start,end);
     if(open==="$"&&/^\d[\d,.]*(?:\s+[A-Za-z][A-Za-z ]*)$/.test(tex)){i=end+close.length;continue;}
     flush(i);parts.push({kind:"math",raw:s.slice(i,end+close.length),value:tex,display});i=end+close.length;cursor=i;
   }else{i+=open.length;}
 }
 flush(s.length);return parts;
}
function compact(value,limit=23){
 const text=scan(value).map(p=>p.kind==="math"?"〔公式〕":p.raw).join(""),chars=Array.from(text);
 return chars.length>limit?chars.slice(0,Math.max(0,limit-1)).join("")+"…":text;
}
function literal(parent,value){parent.appendChild(document.createTextNode(value));}
function inlineText(parent,value,rich){
 if(!rich){literal(parent,value);return;}
 const re=/(\*\*[^*\n]+\*\*|__[^_\n]+__|\*[^*\n]+\*)/g;let last=0;
 for(const m of value.matchAll(re)){
   literal(parent,value.slice(last,m.index));const strong=m[0].startsWith("**")||m[0].startsWith("__");
   const el=document.createElement(strong?"strong":"em");el.textContent=m[0].slice(strong?2:1,strong?-2:-1);parent.appendChild(el);last=m.index+m[0].length;
 }literal(parent,value.slice(last));
}
function appendPart(parent,part,rich,compactMode){
 if(part.kind==="text"){inlineText(parent,part.raw,rich);return;}
 if(part.kind==="code"){
   if(!rich||part.unclosed){const el=document.createElement("span");el.dataset.rnRaw="";el.textContent=part.raw;parent.appendChild(el);return;}
   const el=document.createElement(part.block?"pre":"code");
   el.textContent=part.block?part.value.replace(/^[^\n]*\n/,"").replace(/\n$/,""):part.value;
   el.className="rn-code";parent.appendChild(el);return;
 }
 const el=document.createElement("span");
 if(compactMode&&(part.display||part.value.length>38||/\\(?:begin|frac|dfrac|tfrac|over|sum|int|sqrt)\b/.test(part.value))){
   el.className="rn-math";el.textContent="〔公式〕";el.title=part.raw;parent.appendChild(el);return;
 }
 el.className="rn-math"+(part.display?" rn-display":"");el.title=part.raw;
 try{
   if(!window.katex)throw Error("Math engine unavailable");
   if(/\\(?:html[A-Za-z]*|href|url|includegraphics|class|style|cssId|def|gdef|edef|xdef|let|futurelet|newcommand|renewcommand|global)\b/.test(part.value))throw Error("Unsupported command");
   window.katex.render(part.value,el,{output:"mathml",displayMode:part.display,
     throwOnError:true,strict:"error",trust:false,maxExpand:200,maxSize:10,macros:{}});
   if(!el.querySelector("math"))throw Error("No MathML");
 }catch(e){el.className="rn-math-error";el.textContent=part.raw;el.title="公式未渲染；保留原始内容";}
 parent.appendChild(el);
}
function processText(node){
 const parent=node.parentElement;if(!parent||parent.closest(SKIP))return;
 const parts=scan(node.data);
 if(!parts.some(p=>p.kind==="math"))return;
 const fragment=document.createDocumentFragment(),compactMode=!!parent.closest(".node .heading");
 for(const part of parts)appendPart(fragment,part,false,compactMode);
 node.replaceWith(fragment);
}
function richBlock(host){
 if(host.childElementCount||host.dataset.rnProcessed==="1")return;
 const source=host.textContent,parts=scan(source);
 // Process lines without splitting TeX/code tokens.
 const rows=[[]];
 for(const part of parts){
   if(part.kind!=="text"){rows.at(-1).push(part);continue;}
   part.raw.split("\n").forEach((line,i)=>{if(i)rows.push([]);if(line)rows.at(-1).push({kind:"text",raw:line});});
 }
 const fragment=document.createDocumentFragment();let list=null,listType="",table=null;
 function lineContent(row,parent){for(const p of row)appendPart(parent,p,true,false);}
 function rawLine(row){return row.map(p=>p.raw).join("");}
 function cells(row){const out=[[]];for(const p of row){if(p.kind!=="text"){out.at(-1).push(p);continue;}p.raw.split("|").forEach((s,i)=>{if(i)out.push([]);if(s)out.at(-1).push({kind:"text",raw:s});});}if(out.length>1&&!rawLine(out[0]).trim())out.shift();if(out.length>1&&!rawLine(out.at(-1)).trim())out.pop();return out;}
 for(let i=0;i<rows.length;i++){
   const row=rows[i],raw=rawLine(row),first=row[0],plain=first?.kind==="text"?first.raw:"";
   if(!raw.trim()){list=null;table=null;continue;}
   if(!table&&cells(row).length>1&&i+1<rows.length&&/^\s*\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)+\|?\s*$/.test(rawLine(rows[i+1]))){
     table=document.createElement("table");table.className="rn-md-table";fragment.appendChild(table);
     const tr=table.createTHead().insertRow();for(const cell of cells(row)){const th=document.createElement("th");lineContent(cell,th);tr.appendChild(th);}
     table.createTBody();i++;list=null;continue;
   }
   if(table&&cells(row).length>1){const tr=table.tBodies[0].insertRow();for(const cell of cells(row)){const td=tr.insertCell();lineContent(cell,td);}continue;}table=null;
   const marker=plain.match(/^(\s*[-+*]\s+|\s*\d+\.\s+)/);
   if(marker){
     const type=/\d/.test(marker[0])?"ol":"ul";
     if(!list||listType!==type){list=document.createElement(type);listType=type;fragment.appendChild(list);}
     const li=document.createElement("li");lineContent([{...first,raw:plain.slice(marker[0].length)},...row.slice(1)],li);list.appendChild(li);continue;
   }
   list=null;
   const heading=plain.match(/^(#{1,6})\s+/);
   const el=document.createElement(heading?"h"+Math.min(6,heading[1].length+2):"div");
   el.className="rn-prose-line";lineContent(heading?[{...first,raw:plain.slice(heading[0].length)},...row.slice(1)]:row,el);fragment.appendChild(el);
 }
 host.dataset.rnProcessed="1";host.replaceChildren(fragment);
}
function walk(root){
 if(root.nodeType===Node.TEXT_NODE){processText(root);return;}
 if(root.nodeType!==Node.ELEMENT_NODE||root.closest(SKIP))return;
 if(root.matches("[data-rn-rich]"))richBlock(root);
 for(const el of root.querySelectorAll("[data-rn-rich]"))if(!el.closest(SKIP))richBlock(el);
 const walker=document.createTreeWalker(root,NodeFilter.SHOW_TEXT,{acceptNode(n){
   return n.parentElement?.closest(SKIP)?NodeFilter.FILTER_REJECT:NodeFilter.FILTER_ACCEPT;
 }});
 const nodes=[];while(walker.nextNode())nodes.push(walker.currentNode);
 for(const node of nodes)processText(node);
}
function init(){
 walk(document.body);
 const pending=new Set();let scheduled=false;
 const observer=new MutationObserver(records=>{
   for(const r of records){
     if(r.target.nodeType===Node.TEXT_NODE)pending.add(r.target);
     else if(r.target.nodeType===Node.ELEMENT_NODE&&r.target.matches("[data-rn-rich]")&&r.target.childElementCount===0&&r.target.textContent){
       delete r.target.dataset.rnProcessed;pending.add(r.target);
     }else for(const n of r.addedNodes)pending.add(n);
   }
   if(!scheduled&&pending.size){scheduled=true;queueMicrotask(()=>{scheduled=false;const batch=[...pending];pending.clear();for(const n of batch)if(n.isConnected)walk(n);});}
 });
 observer.observe(document.body,{subtree:true,childList:true,characterData:true});
}
window.RNMath={scan,compact,walk};
if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",init,{once:true});else init();
})();