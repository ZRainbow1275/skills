;(function(){
'use strict';
const id=n=>document.getElementById(n), A=JSON.parse(id('readerData').textContent), S=A.story;
const D=JSON.parse(id('dossierData').textContent), data=Object.fromEntries(D.sources.map(a=>[a.id,a]));
const en=x=>String(x??'').replace(/[&<>'"]/g,a=>({'&':'&amp;','<':'&lt;','>':'&gt;',"'":'&#39;','"':'&quot;'}[a]));
const btn=(k,v,extra='')=>'<button type="button" '+k+' '+extra+'>'+v+'</button>';
const chips=ids=>[...new Set(ids)].filter(s=>data[s]).map(s=>btn('data-quick="'+en(s)+'"',en(s)+' ↗')).join('');
const main=id('synth');
const move=n=>n?.scrollIntoView({block:'start',behavior:'instant'});
if(main){
const pick=main.querySelector('select');
function show(i,scroll=false){
 if(i===S.chapters.length)return move(id('foCompare')||id('operatingTrends')||id('network'));
 main.querySelectorAll('.roPage').forEach((a,n)=>a.hidden=i!==n);
 main.querySelectorAll('.roRail button').forEach((a,n)=>a.setAttribute('aria-pressed',i===n));
 pick.value=String(i);let page=id('roPage'+i),table=page.querySelector('.roTable');
 if(table)page.querySelector('.roTableNote span').hidden=table.scrollWidth<=table.clientWidth;
 if(scroll)move(innerWidth<=1020?pick:main.querySelector('.roGrid'));
}
show(0);pick.onchange=()=>show(+pick.value,true);
main.onclick=e=>{let b=e.target.closest('[data-chap]');if(b)show(+b.dataset.chap,true)};
main.querySelectorAll('.roGrid,.roMobile,select').forEach(n=>n.style.scrollMarginTop='72px');
window.roChap=n=>show(n,false);
}
const tray=document.createElement('dialog');tray.id='roDialog';tray.setAttribute('aria-labelledby','roTitle');document.body.append(tray);
tray.innerHTML='<div class="roTop"><h3 id="roTitle"></h3><button id="roClose">关闭 ×</button></div><div class="roBar"><input type="search" id="roQuery" aria-label="查找记录" placeholder="输入关键词或来源编号"><select id="roFilter" aria-label="分类筛选"></select><small id="roCount" aria-live="polite"></small></div><div class="roBody"></div><div class="roFoot">'+btn('id="roPrev"','← 上一页')+'<span></span>'+btn('id="roNext"','下一页 →')+'</div>';
const area=tray.querySelector('.roBody'),q=id('roQuery'),sel=id('roFilter'),foot=tray.querySelector('.roFoot');
let at=0,lookup=[],tab='',keep=[],previousFocus=null;
const norm=v=>String(v).normalize('NFKC').toLowerCase().replace(/\s/g,'');
function src(s){
 let a=data[s],mark=A.pool[s],link=/^https?:\/\//.test(a.url)?a.url:A.bank[s]?.url||'';
 return '<article><small>'+en(s)+'　'+en(a.publisher)+'　'+en(a.published_at||'')+'</small><h4>'+en(a.title)+'</h4><p>'+en(a.observation)+'</p><div class="roDesc">'+en(a.locator)+'</div>'+(mark?.note?'<div class="roDesc">'+en(mark.note)+'</div>':'')+
 (link?'<a href="'+en(link)+'" target="_blank" rel="noreferrer noopener">打开原文 ↗</a>':'')+
 (A.local[s]?'<small>包内原件　'+en(A.local[s])+'</small>':'')+
 '<div>'+btn('data-source="'+en(s)+'"','资料卡与关联主体 ↗')+'</div></article>'
}
function render(t){
 if(tab==='open')return '<article><small>'+en(t.id)+'　'+en(t.area)+'</small><h4>'+en(t.name)+'</h4><p>'+en(t.q)+'</p>'+(t.known?'<div class="roDesc">'+en(t.known)+'</div>':'')+'<div>'+chips(t.refs||[])+'</div></article>';
 if(tab==='calc')return '<article><small>'+en(t.unit)+'</small><h4>'+en(t.name)+'</h4><code>'+en(t.calculation)+'　＝　'+en(t.value)+' '+en(t.unit)+'</code><p>'+en(t.scope)+'</p><div>'+chips(t.source_ids)+'</div></article>';
 return src(t.id);
}
const desc={open:'未决事项按主体归并。一项可涉及多个问题。',calc:'原值、算式与单位沿用对应报表。百分比按显示精度取舍。',refs:'逐篇登记并按原作去重。查表、节选、同源转载和译本另作定位。全文计数与资料来源总条数分列。',quick:''};
function draw(){
 let keys=q.value.trim().split(/\s+/g).map(norm),all=lookup.filter(x=>(!sel.value||x.group===sel.value)&&keys.every(w=>x.key.includes(w))),max=Math.max(1,Math.ceil(all.length/10));at=Math.max(0,Math.min(max-1,at));
 id('roCount').textContent=all.length+' / '+lookup.length+' 项';
 area.innerHTML=(desc[tab]?'<div class="roDesc">'+desc[tab]+'</div>':'')+(all.slice(at*10,at*10+10).map(v=>render(v.row)).join('')||'<p>未找到匹配记录。</p>');
 foot.hidden=max<=1;foot.querySelector('span').textContent=(at+1)+' / '+max;
 id('roPrev').disabled=!at;id('roNext').disabled=at+1>=max;area.scrollTop=0;
}
function openTab(name,ids=[]){
 tab=name;at=0;sel.innerHTML='';q.value='';
 let d=tab==='open'?A.open:tab==='calc'?A.calc:(tab==='refs'?Object.keys(A.pool):[...new Set(ids)]).map(i=>data[i]).filter(Boolean);
 let title={open:'未决事项',calc:'复算明细',refs:'全文核读清单',quick:'判断依据'}[tab];
 id('roTitle').textContent=title+'　·　'+d.length;
 lookup=d.map(row=>({row,group:tab==='calc'?row.unit:tab==='open'?row.area:A.pool[row.id]?.q||'补充定位',key:norm(JSON.stringify([row,A.pool[row.id]]))}));
 sel.add(new Option(tab==='refs'?'全部问题':tab==='calc'?'全部单位':'全部类别',''));
 for(let x of [...new Set(lookup.map(i=>i.group))].sort())sel.add(new Option(x,x));
 tray.querySelector('.roBar').hidden=tab==='quick'&&d.length<10;
 draw();if(!tray.open){previousFocus=document.activeElement;tray.showModal();document.body.style.overflow='hidden'}
 id('roClose').focus({preventScroll:true});
}
window.roRecord=(name,index)=>{
 openTab(name);
 at=Math.floor(index/10);draw();
 const selected=area.querySelectorAll('article')[index%10];
 if(selected){selected.classList.add('recordMatch');area.scrollTop+=selected.getBoundingClientRect().top-area.getBoundingClientRect().top-6;}
};
tray.addEventListener('close',()=>{document.body.style.overflow='';if(!document.activeElement||document.activeElement===document.body)previousFocus?.focus({preventScroll:true})});
q.oninput=sel.onchange=()=>{at=0;draw()};id('roNext').onclick=()=>{at++;draw()};id('roPrev').onclick=()=>{at--;draw()};
id('roClose').onclick=()=>tray.close();
document.addEventListener('click',e=>{
 let s=e.target.closest('[data-open-ro],[data-quick],[data-source]');
 if(!s)return;if(s.dataset.openRo){openTab(s.dataset.openRo);return}
 if(s.dataset.quick){if(tray.open){const z=s.closest('article'),c=z.querySelector('.roRevert');if(c)c.remove();else z.insertAdjacentHTML('beforeend','<div class="roRevert">'+src(s.dataset.quick)+'</div>');return}
 openTab('quick',s.dataset.quick.split(' '))}
 if(s.dataset.source&&tray.open)tray.close();
},true);
const quote=x=>'"'+String(x??'').replace(/^\s*[=+\-@]/,m=>"'"+m).replaceAll('"','""')+'"';
if(id('foExport'))id('foExport').onclick=()=>{
 const arr=[['来源编号','标题','发布者','发布日期','证据定位','核查结果','网址','核读说明','对应问题'],...Object.keys(A.pool).map(s=>{let v=data[s];return [s,v.title,v.publisher,v.published_at,v.locator,v.observation,v.url,A.pool[s].note,A.pool[s].q]})];
 const link=document.createElement('a');link.href=URL.createObjectURL(new Blob(['\ufeff',arr.map(r=>r.map(quote).join(',')).join('\r\n')],{type:'text/csv;charset=utf-8'}));link.download=(D.meta.spotlight?.label||'公司')+'-全文核读.csv';link.click();setTimeout(()=>URL.revokeObjectURL(link.href),3000)
};
// Append all independent calculations and unresolved items to the print edition.
const appendices=document.createElement('section');
appendices.className='readerAppendices';
function printGroup(title, list, text){
 if(!list.length)return;
 const head=document.createElement('h2');
 head.textContent=title+' · '+list.length;
 appendices.append(head);
 for(const row of list){
   const block=document.createElement('article');
   const name=document.createElement('h3');
   name.textContent=row.name;
   const detail=document.createElement('p');
   detail.textContent=text(row);
   block.append(name,detail);
   appendices.append(block);
 }
}
window.addEventListener('beforeprint',()=>{
 if(appendices.isConnected)return;
 printGroup('复算明细',A.calc,v=>[v.calculation+' ＝ '+v.value+' '+v.unit,v.scope,v.source_ids.join('、')].join('　'));
 printGroup('未决事项',A.open,v=>[v.id,v.area,v.q,v.known,(v.refs||[]).join('、')].filter(Boolean).join('　'));
 if(appendices.children.length)id('sources').before(appendices);
});
window.addEventListener('afterprint',()=>{appendices.remove();appendices.replaceChildren()});
const cardlist=Array.from(id('sourceList').querySelectorAll('[data-source-card]')),pgn=document.createElement('div');pgn.className='roPagination';
pgn.innerHTML=btn('','← 上一页')+'<span></span>'+btn('','下一页 →');id('sourceList').before(pgn);
cardlist.forEach(el=>{let s=el.dataset.sourceCard;if(A.local[s]){let t=document.createElement('p');t.className='roDesc';t.textContent='包内原件　'+A.local[s];el.append(t)}
 if(A.bank[s]){const link=document.createElement('a');link.textContent='原始公告页 ↗';link.href=A.bank[s].url;link.target='_blank';link.rel='noopener noreferrer';el.append(link)}});
let pg=0;
const pageSize=16,store=cardlist.map(c=>{let s=data[c.dataset.sourceCard];return [c,norm([s.id,s.title,s.publisher,s.locator,s.url,s.observation].join(' '))]});
function pages(v){
 const words=id('sourceSearch').value.trim().split(/\s+/g).map(norm);
 const list=store.filter(r=>words.every(w=>r[1].includes(w))).map(r=>r[0]);
 if(v){let at=list.indexOf(id('source-'+v));pg=Math.max(0,Math.floor(at/pageSize))}
 const n=Math.max(1,Math.ceil(list.length/pageSize));pg=Math.min(n-1,Math.max(0,pg));
 const visible=new Set(list.slice(pg*pageSize,pg*pageSize+pageSize));
 cardlist.forEach(c=>{const h=!visible.has(c);if(c.hidden!==h)c.hidden=h});
 pgn.hidden=n===1;pgn.children[0].disabled=!pg;pgn.children[2].disabled=pg+1===n;pgn.children[1].textContent=(pg+1)+' / '+n;
 id('sourceSearchCount').textContent=list.length+' / '+store.length+' 条';
}
if(A.n)id('sourceCount').textContent='去重全文 '+A.n.toLocaleString('zh-CN')+' 篇　·　含定位资料共 '+store.length.toLocaleString('zh-CN')+' 条';
pgn.children[0].onclick=()=>{pg--;pages()};pgn.children[2].onclick=()=>{pg++;pages()};
id('sourceSearch').addEventListener('input',()=>{pg=0;pages()});
window.revealPage=key=>pages(key);
function atHash(){
 try {
  if(location.hash.startsWith('#source-')){
    const key=decodeURIComponent(location.hash.slice(8));id('sourceSearch').value='';pages(key);move(id('source-'+key));
  }
 } catch {}
}
pages();atHash();window.addEventListener('hashchange',atHash);
})();
