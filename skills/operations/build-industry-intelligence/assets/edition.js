(()=>{
'use strict';
const $=(s,root=document)=>root.querySelector(s),all=(s,root=document)=>Array.from(root.querySelectorAll(s));
const articles=all('article'),sources=all('.source'),dialog=$('dialog'),body=document.body;
let n=1,scroll=false,zoom=false;
const btn=(str,fn)=>{let b=document.createElement('button');b.textContent=str;b.onclick=fn;return b};
const norm=s=>s.toLowerCase().normalize('NFKC').replace(/[\s,，]/g,'').replace(/−/g,'-');
const pageFromURL=()=>Number(location.hash.match(/^#(?:p|page=)(\d+)$/)?.[1]||1);
function select(i,reset=false){
 n=Math.max(1,Math.min(articles.length,i));const a=articles[n-1],ch=a.dataset.ch;
 if(reset) articles.forEach((v,j)=>v.hidden=!scroll&&j!==n-1);
 all('nav button').forEach(b=>{b.classList.toggle('on',b.dataset.ch===ch);b.setAttribute('aria-current',b.dataset.ch===ch?'true':'false')});
 $('#tabs').replaceChildren(...articles.filter(v=>v.dataset.ch===ch).map(v=>{
  const b=btn(v.dataset.tab,()=>go(+v.dataset.idx));
  if(v===a){b.className='on';b.setAttribute('aria-current','page')}return b}));
 const tabs=$('#tabs'),t=$('.on',tabs);tabs.scrollLeft=t.offsetLeft-tabs.offsetLeft-(tabs.clientWidth-t.offsetWidth)/2;
 $('#count').textContent=String(n).padStart(2,'0')+' / '+articles.length;
 $('#prev').disabled=n===1;$('#next').disabled=n===articles.length;$('#turn').textContent=n===articles.length?'回到首页 ↑':'下一页 →';
 try{history.replaceState(null,'','#page='+n)}catch{}
}
function go(i){
 if(dialog.open)dialog.close();body.classList.remove('show');select(i,true);
 if(scroll) articles[n-1].scrollIntoView({block:'start'});else window.scrollTo(0,0)
}
$('#prev').onclick=()=>go(n-1);$('#next').onclick=()=>go(n+1);$('#turn').onclick=()=>go(n===articles.length?1:n+1);
$('#mode').onclick=e=>{scroll=!scroll;e.target.textContent=scroll?'逐页':'长卷';go(n)};
$('#expand').onclick=()=>body.classList.toggle('wide');
$('#menu').onclick=()=>body.classList.toggle('show');
window.addEventListener('hashchange',()=>go(pageFromURL()));
window.addEventListener('scroll',()=>{
 if(!scroll)return;
 const i=(scrollY+innerHeight>=document.documentElement.scrollHeight-2)?articles.length:articles.findLastIndex(a=>a.getBoundingClientRect().top<Math.max(150,innerHeight*.25))+1;
 if(i&&n!==i)select(i);
},{passive:true});
function show(key,title){
 if(dialog.open&&key==='#sources'&&!$('#decisions').hidden)$('#all').textContent='查看全部来源';
 all('.area > *').forEach(el=>el.hidden=!el.matches(key));$('#dtitle').textContent=title;
 dialog.classList.toggle('pic',key==='figure');if(!dialog.open)dialog.showModal();$('.area').scrollTop=0;
 if(key==='#lookup')$('#q').focus();else $('#close').focus()
}
function cite(id,page){
 const items=sources.filter(s=>id?s.id==='src-'+id:page?s.dataset.hits.split(' ').includes(String(page)):true);
 sources.forEach(s=>s.hidden=!items.includes(s));$('#all').hidden=!id&&!page;
 show('#sources',(page?'第 '+page+' 页依据':id?'原件定位':'证据索引')+'　·　'+items.length);
}
$('#close').onclick=()=>dialog.close();dialog.onclick=e=>{if(e.target===dialog)dialog.close()};
if($('#methodlink'))$('#methodlink').onclick=()=>show('#method','编制与验收');
$('#claims').onclick=()=>show('#decisions','判断与复核');
$('#all').onclick=$('#evidence').onclick=()=>cite();
all('[data-go]').forEach(b=>b.onclick=()=>go(+b.dataset.go));all('[data-src]').forEach(b=>b.onclick=()=>cite(b.dataset.src));all('[data-list]').forEach(b=>b.onclick=()=>cite(null,+b.dataset.list));
all('[data-image]').forEach(b=>b.onclick=()=>{
 const pic=$('img',b),big=$('figure img');big.src=pic.src;big.alt=pic.alt;$('figcaption').textContent=pic.alt+'　·　'+b.nextElementSibling.textContent;show('figure',$('h3',b.parentElement).textContent)
});
function search(){
 const q=norm($('#q').value);
 const matches=articles.filter(a=>norm(a.textContent+' '+a.dataset.name+' '+all('img',a).map(i=>i.alt).join(' ')).includes(q)).map(a=>btn('P'+a.dataset.idx+'　'+$('h2',a).textContent,()=>go(+a.dataset.idx)));
 if(q) sources.filter(s=>norm(s.textContent).includes(q)).forEach(s=>matches.push(btn(s.id.slice(4)+'　'+$('h3',s).textContent,()=>cite(s.id.slice(4)))));
 $('#results').replaceChildren(...matches);if(!matches.length)$('#results').textContent='未找到相关项目，试试更短的关键词。'
}
$('#q').oninput=search;$('#find').onclick=()=>{search();show('#lookup','搜索全文与原件')};
document.addEventListener('click',e=>{if(!e.target.closest('aside,#menu'))body.classList.remove('show')});
document.addEventListener('keydown',e=>{
 if(e.key==='Escape')body.classList.remove('show');
 if(dialog.open||e.altKey||e.ctrlKey||e.metaKey||e.target.matches('input,select,textarea'))return;
 if(e.key==='/'){e.preventDefault();$('#find').click()}
 if(e.key==='ArrowRight')go(n+1);if(e.key==='ArrowLeft')go(n-1)
});
all('div.explorer').forEach(el=>{
 const rows=all('tbody tr',el),table=$('tbody',el),q=$('input',el),g=$('select',el),heads=all('[data-sort]',el);
 let dir=1,col=-1;
 function filter(){
  let hits=0;for(const r of rows){
   r.hidden=(g.value!==''&&r.cells[+g.dataset.group].dataset.value!==g.value)||!norm(r.textContent).includes(norm(q.value));
   if(!r.hidden)hits++
  }$('output',el).textContent=hits+' / '+rows.length+' 条'
 }
 function sort(j){
  dir=col===j?-dir:-1;col=j;
  const sorted=[...rows].sort((a,b)=>{
   let x=a.cells[j].dataset.value,y=b.cells[j].dataset.value;
   if(!x||!y)return Number(!x)-Number(!y);
   return dir*(Number.isFinite(+x)&&Number.isFinite(+y)?+x-+y:x.localeCompare(y,'zh-Hans-CN',{numeric:true}))
  });table.replaceChildren(...sorted);
  heads.forEach((b,i)=>$('i',b).textContent=i===j?(dir===1?'↑':'↓'):'↕');
  $('.scroll',el).scrollTop=0
 }
 heads.forEach(b=>b.onclick=()=>sort(+b.dataset.sort));
 q.oninput=g.onchange=filter;$('.clear',el).onclick=()=>{q.value='';g.value='';table.replaceChildren(...rows);col=-1;heads.forEach(b=>$('i',b).textContent='↕');filter();$('.scroll',el).scrollTo(0,0)};filter()
});
all('section.replay').forEach(el=>{
 const steps=all('[data-step]',el),states=all('[data-state]',el);
 steps.forEach((b,j)=>b.onclick=()=>{states.forEach((p,i)=>p.hidden=i!==j);steps.forEach((p,i)=>p.setAttribute('aria-pressed',String(i===j)))});steps[0].click()
});
all('div.scenario').forEach(el=>{
 const q=$('input',el),initial=q.value,{start,periods,goal}=el.dataset;
 function calc(){const value=Math.round((+start+(+q.value)*(+periods))*1e8)/1e8,diff=Math.round((value-(+goal))*1e8)/1e8;$('label b',el).textContent=(+q.value).toFixed(2);$('.output strong',el).textContent=value.toFixed(2);$('.output b',el).textContent='较基准 '+(diff>0?'+':'')+(diff.toFixed(2))}
 q.oninput=calc;$('.reset',el).onclick=()=>{q.value=initial;calc()};calc()
});
const panes=all('.scroll');
function checkPan(el){
 const tip=el.previousElementSibling;
 tip.classList.toggle('on',el.scrollWidth>el.clientWidth+1);
}
panes.forEach(el=>{
 const tip=document.createElement('div');tip.className='pan-hint';
 tip.textContent=el.querySelector('table')?'左右滑动查看其余列 ↔':'左右滑动查看完整趋势 ↔';
 el.before(tip)
});
if(window.ResizeObserver){
 const ro=new ResizeObserver(items=>items.forEach(e=>checkPan(e.target)));
 panes.forEach(el=>ro.observe(el))
}else{
 const redraw=()=>panes.forEach(checkPan);
 window.addEventListener('resize',redraw);window.addEventListener('load',redraw);
 document.addEventListener('click',()=>requestAnimationFrame(redraw))
}
go(pageFromURL());
window.addEventListener('load',()=>{if(!scroll)requestAnimationFrame(()=>window.scrollTo(0,0))},{once:true});
})();
