(()=>{
'use strict';
const D=JSON.parse(document.querySelector('#dataset').textContent),$=(s,r=document)=>r.querySelector(s),all=(s,r=document)=>Array.from(r.querySelectorAll(s)),map=(a,f)=>a.map(f).join(''),E=v=>String(v??'—').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])),n=(x,d=2)=>x==null?'—':typeof x==='number'?x.toLocaleString('zh-CN',{maximumFractionDigits:d}):x,sg=(x,d=2)=>x==null?'—':(x>0?'+':'')+n(x,d),tag=(x)=>x<0?'neg':x>0?'pos':'',pad=x=>String(x).padStart(2,'0');
const icons=['M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 17h7 M17.5 14v7','M3 3v18h18 M7 17v-5m5 5V8m5 9V5 M5 9l6-6 4 1 5-3','M5 4h14v16H5z M8 8h8m-8 4h5m-5 4h3','M3 7l9-4 9 4-9 4z M3 12l9 4 9-4 M3 17l9 4 9-4','M4 6h16v15H4z M4 10h16 M8 3v5m8-5v5 M8 14h2m3 0h2m-7 3h2','M3 4h18v13H9l-5 4v-4H3z M7 9h10 M7 12h6','M4 18a8 8 0 0 1 16 0 M9 8a3.5 3.5 0 1 0 7 0 3.5 3.5 0 1 0-7 0 M3 20h18','M5 22V3m0 1h8l1 2h6l-2 5 2 4h-7l-1-2H5','M4 5h16M4 12h16M4 19h16','M10 3a7 7 0 1 0 0 14 7 7 0 1 0 0-14 M15 15l6 6','M5 3h10l4 4v14H5z M14 3v5h5M8 12h8m-8 4h6','M12 3v12m-5-5 5 5 5-5M4 15v6h16v-6','M5 5l14 14M19 5 5 19','M4 12h16m-6-6 6 6-6 6','M6 18 18 6M8 6h10v10','M20 12H4m6 6-6-6 6-6','M4 5h16v14H4z M8 2v6m8-6v6M3 11h18M8 15h8','M3 4h18v16H3z M3 10h18m-12 0v10m6-10v10','M12 3v18m-9-9h18','M20 11a8 8 0 1 0-2 7m2-7V5m0 6h-6'];
const ico=i=>'<svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><path d="'+icons[i]+'"/></svg>',C=['#234f74','#00887b','#c4623b','#766a9a','#b68b44','#587e92','#266371'],T=C[1],R=C[2],B=C[0],gcol=x=>x<0?R:T;
const btn=(label,attr,cl='chip')=>'<button type="button" class="'+cl+'" '+attr+'>'+label+'</button>',text=(x,y,t,cl='',align='middle')=>'<text x="'+x+'" y="'+y+'" text-anchor="'+align+'" class="'+cl+'">'+E(t)+'</text>',line=(x,y,x2,y2,col='#c6d4dd',s=1,ext='')=>'<line x1="'+x+'" y1="'+y+'" x2="'+x2+'" y2="'+y2+'" stroke="'+col+'" stroke-width="'+s+'" '+ext+'/>',box=(x,y,w,h,c,ext='')=>'<rect x="'+x+'" y="'+y+'" width="'+Math.max(0,w)+'" height="'+Math.max(0,h)+'" rx="3" fill="'+c+'" '+ext+'/>',pt=(x,y,r,c,ext='')=>'<circle cx="'+x+'" cy="'+y+'" r="'+r+'" fill="'+c+'" '+ext+'/>',tip=t=>'tabindex="0" role="button" data-tip="'+E(t)+'" aria-label="'+E(t)+'"',svg=(w,h,inner,name,min)=>'<div class="svwrap"><svg class="sv" style="--min:'+(min||w*.74)+'px" viewBox="0 0 '+w+' '+h+'" role="group" aria-label="'+E(name)+'">'+inner+'</svg></div>';
const legend=items=>'<div class="legend">'+map(items,([k,c])=>'<span class="key"><i style="background:'+c+'"></i>'+E(k)+'</span>')+'</div>',chips=(items,active=0)=>'<div class="seg">'+map(items,(s,i)=>btn(E(s),'data-switch="'+i+'" aria-pressed="'+(i===active)+'"',i===active?'active':''))+'</div>',src=(id,label)=>btn(ico(10)+E(label||id),'data-src="'+E(id)+'"','src'),sourceList=a=>a.length>8?btn(ico(10)+'核对 '+a.length+' 份原件','data-many="'+E(a.join(','))+'"','src'):map(a.slice(0,4),x=>src(x,D.sources[x].short||x))+(a.length>4?btn('另 '+(a.length-4)+' 件','data-many="'+E(a.join(','))+'"','src'):'');
function bars(o){
 const a=o.rows,lo=Math.min(0,...a.map(v=>v[1])),hi=Math.max(0,...a.map(v=>v[1])),f=x=>100*(x-lo)/(hi-lo||1);
 return '<div style="--lab:'+(o.label||108)+'px;--num:'+(o.num||78)+'px">'+map(a,([k,v,s,id],i)=>{
 let c=o.div?gcol(v):i===0?T:B;
 return btn('<span class="barname">'+E(k)+'</span><span class="rail"><s style="left:'+f(0)+'%"></s><i style="left:'+Math.min(f(v),f(0))+'%;width:'+Math.abs(f(v)-f(0))+'%;background:'+c+'"></i></span><span class="barval" style="color:'+c+'">'+E(s??n(v))+'</span>',id?'data-src="'+E(id)+'"':'data-tip="'+E([k,s??v,o.unit||''].join(' · '))+'"','railrow')})+'</div>'
}
function part(o){
 return legend(o.labels.map((s,i)=>[s,C[i]]))+map(o.rows,([k,vs],j)=>{
 let tot=vs.reduce((a,b)=>a+b,0);
 return '<div class="share"><div class="split"><b>'+E(k)+'</b><small>'+E(o.totals?.[j]||n(tot)+(o.unit||''))+'</small></div><div class="segment">'+map(vs,(v,i)=>'<i style="background:'+C[i]+';width:'+(100*v/(tot||1))+'%" '+tip(k+' · '+o.labels[i]+'　'+n(v)+(o.unit||'')+'　'+n(v/(tot||1)*100,1)+'%')+'>'+(v/(tot||1)>.115?n(v):'')+'</i>')+'</div></div>'
 })
}
function chart(o){
 const a=o.rows,names=o.labels,full=o.span===12,W=full?940:510,H=full?285:242,x0=55,y0=27,hh=H-70,ww=W-x0-30;
 let vals=a.flatMap(r=>r.slice(1)).filter(v=>v!==null);if(o.ref!=null)vals.push(o.ref);
 let lo=Math.min(...vals),hi=Math.max(...vals);if(o.zero){lo=Math.min(lo,0);hi=Math.max(hi,0)}
 if(hi===lo){let border=Math.max(1,Math.abs(hi)*.08);lo-=border;hi+=border}let space=hi-lo;const y=v=>y0+hh*(o.reverse?(v-lo)/space:(hi-v)/space),x=i=>x0+i*ww/(a.length-1);
 let s='';
 for(let j=0;j<=4;j++){let v=lo+space*j/4;s+=line(x0,y(v),W-25,y(v),'#dbe5ec',1,'stroke-dasharray="4 3"')+text(x0-10,y(v)+4,n(v,o.digits??1),'axislabel','end')}
 if(o.ref!=null)s+=line(x0,y(o.ref),W-25,y(o.ref),R,1.5,'stroke-dasharray="6 5"');
 for(let i=0;i<a.length;i++)s+=text(x(i),H-17,a[i][0],'axislabel');
 names.forEach((nm,j)=>{
 let prev=null;
 a.forEach(([k,...vs],i)=>{let v=vs[j];if(v==null){prev=null;return}
 let at=x(i),t=y(v),col=C[j];
 if(prev)s+=line(...prev,at,t,col,j?2.4:2.8,i>=o.forecast?'stroke-dasharray="6 5"':'');
 let msg=k+' · '+nm+'　'+n(v)+(o.unit||'');s+=pt(at,t,4,col,'stroke="white" stroke-width="1.3" '+tip(msg));
 if((names.length===1&&(a.length<=8||full))||o.show===true||(j===0&&(i===0||i===a.length-1)))s+=text(at,t-10,n(v),'bold');
 prev=[at,t]
 })});
 return legend(names.map((s,i)=>[s,C[i]]).concat(o.ref!=null?[[o.refLabel||'阈值 '+o.ref,R]]:[]))+svg(W,H,s,o.title,Math.max(330,a.length*43))
}
function change(o){
 let data=o.rows,w=o.span===12?930:510,H=47+data.length*47,x0=117,l=w-x0-85,lo=Math.min(0,...data.flatMap(r=>r.slice(1,3))),hi=Math.max(...data.flatMap(r=>r.slice(1,3))),x=v=>x0+(v-lo)/(hi-lo||1)*l;
 let s='';
 data.forEach(([k,a,b,disp],i)=>{let y=33+i*47;
 s+=text(0,y+5,k,'bold','start')+line(x0,y,w-77,y,'#eef3f6',9)+line(x(a),y,x(b),y,gcol(b-a),3)+pt(x(a),y,5,'white','stroke="'+B+'" stroke-width="2" '+tip(k+' · '+o.labels[0]+'　'+n(a)))+pt(x(b),y,5.6,gcol(b-a),tip(k+' · '+o.labels[1]+'　'+n(b)))+text(x(a),y-10,n(a),'axislabel')+text(x(b),y+19,n(b),'bold')+text(w-1,y+5,disp??sg(b-a),'bold','end')});
 return legend([[o.labels[0]+' ○',B],[o.labels[1]+' ●　增加',T],['减少',R]])+svg(w,H,s,o.title,450)
}
function bridge(o){
 const a=o.rows,w=o.span===12?925:510,H=240,dx=(w-12)/a.length,bar=dx*.63;let run=0;
 let vals=a.map(([k,v,type])=>{let base=type?0:run;run=base+v;return [k,base,run,type,v]});
 const lo=Math.min(0,...vals.flatMap(v=>v.slice(1,3))),hi=Math.max(0,...vals.flatMap(v=>v.slice(1,3))),y=v=>28+147*(hi-v)/(hi-lo||1);
 let s=line(5,y(0),w-5,y(0));
 vals.forEach(([k,base,v,t,dy],i)=>{let x=6+dx*(i+.5),top=Math.min(y(base),y(v));
 if(i<vals.length-1)s+=line(x+bar/2,y(v),x+dx-bar/2,y(v),'#708a9d',1.4,'stroke-dasharray="4 3"');
 s+=box(x-bar/2,top,bar,Math.max(1,Math.abs(y(v)-y(base))),t?B:gcol(dy),tip(k+' · '+(t?n(v):sg(dy))+' '+(o.unit||'')))+text(x,top-9,t?n(dy):sg(dy),'bold')+text(x,H-24,k,'')
 });
 return legend([['总量',B],['增加',T],['减少',R]])+svg(w,H,s,o.title,Math.max(365,85*a.length))
}
function matrix(o){
 let a=o.rows.flatMap(r=>r.slice(1)).filter(x=>x!==null),hi=o.limit||Math.max(...a.map(Math.abs))||1;
 let shade=v=>{
 if(v==null)return ['#f0f3f5','#748a9b'];
 let i=o.cuts?o.cuts.filter(t=>Math.abs(v)>=t).length:Math.min(4,Math.ceil(Math.abs(v/hi)*4));
 let c=o.div?(v<0?['#fcf2ee','#f7e3da','#efb99f','#c97454','#a34227']:['#eef8f6','#d5eee9','#93d3c7','#338d82','#00665c']):['#edf3f8','#d6e6f1','#a7c8de','#5689b0','#184e77'];
 return [c[i],i>2?'white':'#18364b']};
 const list=o.keys||[0,.25,.5,.75,1].map(x=>Math.round(hi*x*100)/100);
 const colorbar=o.div?legend([[o.down||'下降',R],['接近零','#e3eeeb'],[o.up||'增加',T],['空缺','#e7ecee']]):legend(list.map((v,i)=>[o.keyText?.[i]??(n(v)+(o.suffix||'')),shade(v)[0]]));
 return colorbar+'<div class="scroll"><table class="data heatmap"><thead><tr>'+map(o.cols,x=>'<th>'+E(x)+'</th>')+'</tr></thead><tbody>'+map(o.rows,([k,...v],i)=>'<tr><td><b>'+E(k)+'</b></td>'+map(v,(a,j)=>{let [b,c]=shade(a),d=o.display?.[i]?.[j]??(a==null?'—':(o.div?sg(a):n(a))+(o.suffix||''));return '<td>'+btn(E(d),'style="--bg:'+b+';--fg:'+c+'" data-cell="'+i+','+j+'" aria-label="'+E(k+' · '+o.cols[j+1]+' · '+d)+'"','heat')+'</td>'})+'</tr>')+'</tbody></table></div><div class="drill" aria-live="polite"></div>'
}
function cloud(o){
 const a=o.rows,w=925,h=344,l=62,r=w-26,t=21,b=h-48,max=Math.max(...a.flatMap(x=>x.slice(1,3)))*1.06||1,x=v=>l+(r-l)*Math.sqrt(v/max),y=v=>b-(b-t)*Math.sqrt(v/max);
 let s='';for(let j=0;j<5;j++){let v=+(max*(j/4)**2).toPrecision(3);s+=line(l,y(v),r,y(v),'#dae6ec')+line(x(v),t,x(v),b,'#e8eff3')+text(l-8,y(v)+3,n(v,Math.min(15,Math.max(2,3-Math.floor(Math.log10(max))))),'axislabel','end')+text(x(v),b+16,n(v,Math.min(15,Math.max(2,3-Math.floor(Math.log10(max))))),'axislabel')}
 s+=line(l,b,r,t,'#7797a5',1.5,'stroke-dasharray="4 5"')+text(l,t-4,o.labels[1],'bold','start')+text(r,b+40,o.labels[0],'bold','end');
 a.forEach(([k,u,v,id])=>{s+=pt(x(u),y(v),4.4,v===u?'#83929d':gcol(v-u),'opacity=".68" stroke="white" stroke-width=".7" '+tip(k+' · '+n(u)+' → '+n(v)+'　'+sg(v-u))+(id?' data-detail="'+E(id)+'"':''))});
 return legend([['高于对角线 · 增长',T],['低于对角线 · 回落',R],['持平','#83929d'],['两轴均采用平方根刻度','#7697a5']])+svg(w,h,s,o.title,640)
}
function gallery(o){
 return '<div class="pics" style="--n:'+Math.min(o.rows.length,3)+'">'+map(o.rows,([id,k,v])=>btn('<img src="'+D.images[id].src+'" alt="'+E(D.images[id].alt)+'"><span><b>'+E(k)+'</b><small>'+E(v)+'</small></span>','data-pic="'+E(id)+'"','picture '+(o.layout||'')))+'</div>'
}
function flow(o){return '<div class="steps">'+map(o.rows,([k,v,t])=>'<div class="step"><small>'+E(k)+'</small><b>'+E(v)+'</b><span>'+E(t)+'</span></div>')+'</div>'}
function pair(o){return '<div class="case">'+map(o.rows,([k,v,t])=>'<div><small>'+E(k)+'</small><b>'+E(v)+'</b><span>'+E(t)+'</span></div>')+'</div>'}
function timeline(o){return map(o.rows,([k,v,t])=>'<div class="time"><small>'+E(k)+'</small><div><b>'+E(v)+'</b><p>'+E(t)+'</p></div></div>')}
function replay(o){
 return chips(o.rows.map(a=>a[0]))+'<div class="result" aria-live="polite"></div><div class="caption" style="margin:10px auto 0">'+E(o.context)+' · '+E(o.stop)+'</div>'
}
function scenario(o){
 return '<div class="split"><b>'+E(o.knob)+'</b><strong class="knob"></strong></div><input class="rate" aria-label="'+E(o.knob)+'" type="range" min="'+o.min+'" max="'+o.max+'" step="'+o.step+'" value="'+o.rate+'"><div class="split"><small>'+o.min+'</small><small>'+o.max+'</small></div><div class="result" aria-live="polite"></div>'+btn(ico(19)+'恢复基准','data-reset','outline')
}
const norm=s=>String(s).normalize('NFKC').replace(/[\s,，]/g,'').toLowerCase();
function pick(a,label,nm,sel=''){return '<select class="pick" aria-label="'+E(label)+'" data-filter="'+nm+'"><option value="">'+E(label)+'</option>'+map([...new Set(a)].filter(x=>x!=null&&x!==''),k=>'<option '+(k===sel?'selected':'')+' value="'+E(k)+'">'+E(k)+'</option>')+'</select>'}
function download(name,rows){
 const cell=v=>{let s=String(v??'');if(/^[\s]*[=+@-]/.test(s)&&!/^[-+]?\d+(\.\d+)?%?$/.test(s))s="'"+s;return '"'+s.replaceAll('"','""')+'"'};
 const url=URL.createObjectURL(new Blob(['\uFEFF'+rows.map(a=>a.map(cell).join(',')).join('\r\n')],{type:'text/csv;charset=utf-8'}));
 let a=document.createElement('a');a.href=url;a.download=figName(name)+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),5000)
}
function pager(p,size,len){
 let max=Math.max(1,Math.ceil(len/size));return '<div class="pager"><output>'+n(len)+' 条</output>'+btn(ico(15),'aria-label="上一组" data-more="-1" '+(p===0?'disabled':''),'')+'<span>'+(p+1)+' / '+max+'</span>'+btn(ico(13),'aria-label="下一组" data-more="1" '+(p>=max-1?'disabled':''),'')+'</div>'
}
function explore(o){return '<div class="tools"><input class="field" type="search" aria-label="筛选明细" placeholder="输入关键词…">'+map(o.filters||[],i=>pick(o.rows.map(r=>r[i]),'全部'+o.cols[i],i))+btn('重置','data-clear')+btn(ico(11)+'导出','data-csv')+'</div><div class="outlet"></div>'}
function wireExplorer(el,o){
 let p=0,s=-1,dir=-1,size=o.size||16,arr=[],q=$('input',el),sel=all('select',el),run=()=>{
 arr=o.rows.map((r,i)=>[r,i]).filter(([r])=>sel.every(a=>!a.value||String(r[a.dataset.filter])===a.value)&&norm(r.join(' ')).includes(norm(q.value)));
 if(s>=0)arr.sort(([a],[b])=>{let u=a[s],v=b[s];if(u==null||v==null)return Number(u==null)-Number(v==null);return dir*(typeof u==='number'&&typeof v==='number'?u-v:String(u).localeCompare(v,'zh-CN',{numeric:true}))});
 let row=([r,i])=>'<tr>'+map(r,(v,j)=>'<td class="'+(o.wrap?.includes(j)?'wrap ':'')+(o.signed?.includes(j)?tag(v):'')+'">'+E(v==null?'—':(o.signed?.includes(j)?sg(v):n(v))+(o.percent?.includes(j)?'%':''))+'</td>')+'<td>'+src(o.rowRefs[i],'原件')+'</td></tr>';
 $('.outlet',el).innerHTML='<div class="scroll max"><table class="data"><thead><tr>'+map(o.cols,(k,j)=>'<th>'+btn(E(k)+(s===j?(dir>0?' ↑':' ↓'):' ↕'),'data-sort="'+j+'"','')+'</th>')+'<th>定位</th></tr></thead><tbody>'+map(arr.slice(size*p,size*(p+1)),row)+'</tbody></table></div>'+(arr.length?'':'<p class="caption">没有匹配项，请清除筛选。</p>')+pager(p,size,arr.length);notice(el)
 };
 q.oninput=()=>{p=0;run()};sel.forEach(e=>e.onchange=()=>{p=0;run()});
 el.onclick=e=>{let b=e.target.closest('button');if(!b)return;let t=b.dataset;if('sort'in t){let i=+t.sort;dir=i===s?-dir:-1;s=i;p=0;run()}if('more'in t){p+=+t.more;run()}if('clear'in t){p=0;s=-1;q.value='';sel.forEach(x=>x.value='');run()}if('csv'in t)download(o.title,[o.cols.concat('原件链接'),...arr.map(([r,i])=>r.concat(D.sources[o.rowRefs[i]].url))])};run()
}

const draws={bars,part,chart,change,bridge,matrix,cloud,gallery,flow,pair,timeline,replay,scenario,explore};
const dialog=$('dialog'),inside=$('.inner'),chaps=D.chapters,tiles=chaps.flatMap(c=>c.tiles),db=D.sources;let idx=0,allchap=false;
function notice(el){
 all('.svwrap,.scroll',el).forEach(v=>{
 if(v.closest('.leadplot'))return;
  if(!v.clientWidth)return;
  let msg=v.previousElementSibling;
  if(!msg?.matches('.micro')){msg=document.createElement('div');msg.className='micro';msg.textContent='左右滑动查看完整图表 ↔';v.before(msg)}
  msg.hidden=v.scrollWidth<=v.clientWidth+2
 })
}
function show(t,s,cl=''){
 dialog.className=cl;$('#label').textContent=t;inside.innerHTML=s;inside.scrollTop=0;
 if(!dialog.open)dialog.showModal();$('#x').focus();notice(inside)
}
/*@atlas-shelf*/
/*@atlas-figures*/
function wire(el,original){
 let v=0;
 function draw(){
 el.dataset.view=String(v);let o=original.views?{...original,...original.views[v]}:original;
 $('.chart',el).innerHTML=draws[o.kind](o);
 let box=$('.chart',el);$('.note',el).textContent=o.note;$('.head h2',el).textContent=o.title;
 if($('.explain',el))$('.explain',el).hidden=!o.detail;
 if($('.read',el)){$('.read',el).textContent=o.take||'';$('.read',el).hidden=!o.take}
 if($('.showcase [data-jump]')?.dataset.jump===o.id)requestAnimationFrame(renderFocus);
 if($('.artbtn',el))$('.artbtn',el).setAttribute('aria-label','下载矢量图 '+o.title);
 if(original.views){
  $('.choices',el).innerHTML=chips(original.views.map(x=>x.tab),v);
  all('.choices button',el).forEach(b=>b.onclick=()=>{v=+b.dataset.switch;draw()});
 }
 if(o.kind==='matrix'){
  let select=(b)=>{
   let [i,j]=b.dataset.cell.split(',').map(Number);all('[data-cell]',box).forEach(q=>q.classList.toggle('sel',q===b));
   let det=o.details?.[i]?.[j],id=o.cells?.[i]?.[j]||o.rowRefs?.[i]||o.refs[0];
   $('.drill',box).innerHTML='<b>'+E(o.rows[i][0])+'</b><span>'+E(o.cols[j+1])+'</span><strong>'+E(b.textContent)+'</strong>'+(det?'<div>'+E(det)+'</div>':'')+(o.paths?.[i]?.[j]?'':src(id,'查原数'))+(o.paths?.[i]?.[j]?btn('查阅该组','data-pool="'+E(o.paths[i][j])+'"','src'):'')
  };all('.heat',box).forEach(b=>b.onclick=()=>select(b));select(all('.heat',box)[o.active||0])
 }
 if(o.kind==='scenario'){
  let inp=$('input',box);
  const calc=()=>{let v=+inp.value,res=+(o.start+o.periods*v).toFixed(o.places??2),dif=+(res-o.base).toFixed(o.places??2);$('.knob',box).textContent=n(v,3);$('.result',box).innerHTML='<div class="ruler"><b class="big">'+n(res,3)+E(o.unit)+'</b><strong class="'+tag(dif)+'">较基准 '+sg(dif,3)+'</strong></div><div class="caption">'+E(o.formula||'')+'</div>'};
  inp.oninput=calc;$('[data-reset]',box).onclick=()=>{inp.value=o.rate;calc()};calc()
 }
 if(o.kind==='replay'){
  let sel=i=>{let r=o.rows[i];$('.result',box).innerHTML='<div class="ruler"><b class="big">'+E(r[1])+'</b><strong>'+E(r[2])+'</strong></div><p style="margin-top:9px">'+E(r[3])+'</p>';
   all('[data-switch]',box).forEach((b,j)=>{b.classList.toggle('active',i===j);b.setAttribute('aria-pressed',String(i===j))})};
  all('[data-switch]',box).forEach(b=>b.onclick=()=>sel(+b.dataset.switch));sel(0)
 }
 if(o.kind==='explore')wireExplorer(box,o);
 if($('[data-tip]',box)){
  const output=document.createElement('div');output.className='xlabel';output.setAttribute('aria-live','polite');box.append(output);
  const report=t=>{output.textContent=t.dataset.tip;if(t.dataset.detail)output.append('　',...new DOMParser().parseFromString(src(t.dataset.detail,'查原数'),'text/html').body.childNodes)};
  all('[data-tip]',box).forEach(b=>{b.onmouseenter=b.onfocus=b.onclick=()=>report(b);b.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();report(b)}}});
  if(o.kind==='bars'){output.hidden=true;box.addEventListener('click',()=>{output.hidden=false})}
  report(all('[data-tip]',box)[o.highlight??0])
 }
 notice(box);
 }draw()
}
function tile(o,j,i){
 return '<section class="tile" data-kind="'+o.kind+'" style="--span:'+o.span+'" id="'+o.id+'"><div class="ftop"><span>FIG. '+pad(i+1)+'.'+pad(j+1)+'　/　'+E(o.tag)+'</span>'+(chartTypes.has(o.kind)?'<div class="figtools">'+btn(ico(17)+' 数值','data-grid="'+o.id+'" aria-label="本图数据表"','gridbtn')+btn(ico(11)+' SVG','data-art="'+o.id+'" aria-label="下载矢量图 '+E(o.title)+'"','artbtn')+'</div>':'')+'</div><div class="head"><h2>'+E(o.title)+'</h2></div><div class="note">'+E(o.note)+'</div><div class="choices"></div><div class="chart"></div><div class="foot">'+'<div class="read">'+E(o.take||'')+'</div>'+'<div class="refs">'+sourceList(o.refs)+((o.detail||o.views?.some(v=>v.detail))?btn('核算与判断 '+ico(14),'data-info="'+o.id+'"','explain'):'')+'</div></div></section>'
}
/*@atlas-lead*/
function select(i){idx=i;all('nav button').forEach((b,j)=>{b.classList.toggle('active',j===idx);b.setAttribute('aria-current',j===idx?'page':'false')})}
function go(i,id){
 document.body.classList.remove('open');dialog.close();select(i);
 all('main article').forEach((a,j)=>a.hidden=!allchap&&j!==idx);
 if(id||allchap)document.getElementById(id||'ch'+idx)?.scrollIntoView({block:'start'});else window.scrollTo(0,0);
 try{history.replaceState(null,'','#'+(id||chaps[idx].key))}catch{}
 notice($('main'));if(i===0||allchap)renderFocus()
}
function jump(id){
 const i=chaps.findIndex(a=>a.tiles.some(o=>o.id===id));if(i>=0)go(i,id)
}
function hash(){const s=location.hash.slice(1);let j=chaps.findIndex(a=>a.key===s);if(j>=0)go(j);else if(tiles.some(o=>o.id===s))jump(s);else go(0)}
function assess(i){
 const a=chaps[i];show(a.label+' · 判断复核',map([['本期判断',a.title.replace('|','')],['依据',a.reason],['另一种解释',a.rival],['何时改判',a.trigger],['复核日期',a.date],['行动',a.action]],([k,v])=>'<div class="entry"><small>'+k+'</small><p>'+E(v)+'</p></div>')+'<div class="refs">'+sourceList(a.refs)+'</div>')
}
function library(init='',mode=0){
 const pub=Array.from(new Set(D.reads.map(a=>a[1]))).sort(),tags=Array.from(new Set(D.reads.map(a=>a[2]))).sort();
 show('资料库　'+n(D.reads.length)+' 篇',chips(['阅读索引','出处索引','报告内查找'],mode)+'<div class="tools"><input aria-label="搜索资料库" class="field" placeholder="检索标题、机构、阅读发现或原句" type="search">'+pick(pub,'全部来源','pub')+pick(tags,'全部主题','key')+pick(Array.from(new Set(D.reads.map(a=>a[0].slice(0,7)))).sort().reverse(),'全部月份','month')+btn('清空','data-clear')+'</div><div id="list"></div>','wide');
 const inp=$('input',inside),selects=all('select',inside),list=$('#list');if(mode===0&&init.startsWith('pool|')){let [,month,tag]=init.split('|');selects[1].value=tag;selects[2].value=month}else inp.value=init;
 let subset=init.startsWith('group|')?new Set(D.groups?.[init.split('|')[1]]||[]):null;
 if(subset){inp.value='';$('#label').textContent='该格命中　'+n(subset.size)+' 篇'}
 let pg=0,results=[],size=16;
 const draw=()=>{
 const q=norm(inp.value),[pub,tag,month]=selects.map(a=>a.value);
 selects.forEach(x=>x.hidden=mode!==0);
 if(mode===0)results=D.reads.filter(a=>(!subset||subset.has(a[6]))&&(!pub||a[1]===pub)&&(!tag||a[2]===tag)&&(!month||a[0].startsWith(month))&&(!q||norm([...a.slice(0,5),a[6],D.locators?.[a[6]]?.[0]||''].join('')).includes(q)));
 else if(mode===1)results=Object.entries(db).filter(([k,v])=>!q||norm(k+v.title+v.note).includes(q));
 else results=tiles.filter(o=>!q||norm(JSON.stringify(o)).includes(q));
 const line=a=>{
  if(mode===2)return '<div class="entry">'+btn(E(a.title)+' '+ico(14),'data-jump="'+a.id+'"','src')+'<p class="fine">'+E(a.note)+'</p></div>';
  if(mode===1){let [id,u]=a;return '<div class="entry"><small>'+E(u.date)+'</small><h3>'+src(id)+'　'+E(u.title)+'</h3><p class="fine">'+E(u.note)+'</p></div>'}
  return '<div class="entry"><div class="by"><b>'+E(a[2])+'</b>'+E(a[0])+'　'+E(a[1])+'<i>'+E(a[6])+'</i></div><h3><a href="'+E(a[5])+'" target="_blank" rel="noreferrer noopener">'+E(a[3])+' ↗</a></h3><div class="summary">'+E(a[4])+'</div>'+locate(a)+'</div>'
 };
 list.innerHTML=(mode===0?'<div class="libintro">本地收录题名、日期和阅读发现。点标题访问发布者原文。'+btn(ico(11)+' 筛选结果','id="subset"','src')+'</div>':'')+pager(pg,size,results.length)+map(results.slice(pg*size,(pg+1)*size),line)+(results.length?pager(pg,size,results.length):'<p>清空筛选可恢复全部记录。</p>');
 if(mode===0)$('#subset').onclick=()=>download('阅读索引_已筛选',[['日期','来源','主题','题名','阅读发现','原件','核读编号','原文定位短语','正文字数'],...results.map(a=>a.concat((D.locators?.[a[6]]||['','']).slice(0,2)))]);
 all('[data-more]',list).forEach(b=>b.onclick=()=>{pg+=+b.dataset.more;draw();inside.scrollTop=0})
 };
 all('[data-switch]',inside).forEach(b=>b.onclick=()=>library(inp.value,+b.dataset.switch));
 inp.oninput=()=>{pg=0;draw()};selects.forEach(x=>x.onchange=()=>{pg=0;draw()});
 $('[data-clear]',inside).onclick=()=>{pg=0;subset=null;$('#label').textContent='资料库　'+n(D.reads.length)+' 篇';inp.value='';selects.forEach(x=>x.value='');draw()};draw();inp.focus()
}
function method(){
 show('研究范围与复核',map(D.method,([k,v])=>'<section class="entry"><h3>'+E(k)+'</h3><p class="summary">'+E(v)+'</p></section>')+'<p>'+btn(ico(11)+'导出阅读索引','id="readcsv"')+'</p>');
 $('#readcsv').onclick=()=>download(D.title+'阅读索引',[['日期','来源','主题','题名','阅读发现','原件','核读编号'],...D.reads])
}
$('header').innerHTML=btn(ico(8),'id="menu" aria-label="栏目"','icon')+'<div class="word"><b><svg viewBox="0 0 40 40" aria-hidden="true"><path d="M6 30V20h6v10zm10 0V14h6v16Z" fill="#70e2ca"/><path fill="white" d="M26 30V7h6v23Z"/></svg></b><div>'+E(D.title)+'<small>'+E(D.brand)+'</small></div></div><div class="stamp"><b>'+E(D.issue)+'</b><small>'+E(D.editionLabel)+'</small></div><div class="acts">'+btn(ico(9)+'<span class="txt">查找</span>','id="find" aria-label="查找"','icon')+btn(ico(3)+'<span>原件馆</span>','data-shelf="0"','chip rawtop')+btn(ico(10)+'<span class="txt">资料库</span><strong>'+n(D.reads.length)+'</strong>','id="lib" aria-label="资料库"')+btn(ico(11)+'<span class="txt">数据底表</span>','id="base" aria-label="数据底表"','chip out')+btn(ico(17),'id="mode" aria-label="切换长卷" title="切换长卷"','icon')+'</div><div class="progress"></div>';
$('aside').innerHTML='<div class="kicker">本期目录<i>08</i></div><nav>'+map(chaps,(a,i)=>btn(ico(i)+E(a.label)+'<i>'+pad(a.tiles.length)+'</i>','data-ch="'+i+'"',''))+'</nav><div class="sub">'+btn('<span class="pile">'+map(pictures.slice(0,3).reverse(),k=>'<img src="'+E(D.images[k].src)+'" alt="">')+'</span><span class="std">原件馆'+ico(14)+'<small>'+n(pictures.length)+' 图 · '+n(Object.keys(db).length)+' 项来源</small></span>','id="raw"','')+btn(ico(11)+'数据底表','id="csvphone"','')+btn(ico(16)+'判断复核','id="judgement"','')+btn(ico(0)+'研究范围','id="method"','')+'<small>'+E(D.cutoff)+'<br>'+E(D.scope)+'</small></div>';
$('main').innerHTML=map(chaps,chapter);$('#x').innerHTML=ico(12);
for(let t of tiles)wire(document.getElementById(t.id),t);
$('#mode').onclick=e=>{allchap=!allchap;e.currentTarget.classList.toggle('active',allchap);e.currentTarget.title=allchap?'恢复分栏':'切换长卷';e.currentTarget.setAttribute('aria-pressed',String(allchap));go(idx)};
$('#menu').onclick=()=>document.body.classList.add('open');$('#shade').onclick=()=>document.body.classList.remove('open');
$('#lib').onclick=()=>library();$('#find').onclick=()=>library('',2);$('#method').onclick=method;$('#raw').onclick=()=>shelf(0);$('#csvphone').onclick=()=>$('#base').click();$('#judgement').onclick=()=>assess(idx);
function currentTile(o){
 const i=Number(document.getElementById(o.id)?.dataset.view||0);
 return o.views?{...o,...o.views[i]}:o
}
$('#base').onclick=()=>show('图表与底表','<div class="snav">'+btn('随刊原图','data-shelf="0"')+btn('原文与出处','data-shelf="3"')+btn('阅读索引','data-dir="0"')+'</div><p class="fine">图表按当前选中的视图导出。切换视图后可下载相应的另一组数据。</p>'+map(tiles.filter(o=>o.kind==='explore'||chartTypes.has(o.kind)).map(currentTile),o=>'<div class="entry"><div class="split"><b>'+E(o.title)+'</b>'+btn('查看 '+ico(14),'data-jump="'+o.id+'"')+'</div><p class="fine">'+n(o.rows.length)+' 行　'+(o.tab?E(o.tab)+'　':'')+E(o.note)+'</p>'+btn(ico(11)+'下载 CSV','data-export="'+o.id+'"','src')+'</div>'));
$('#x').onclick=()=>dialog.close();dialog.onclick=e=>{if(e.target===dialog&&e.clientX<dialog.getBoundingClientRect().left)dialog.close()};
document.addEventListener('click',ev=>{
 let b=ev.target.closest('button');if(!b)return;let t=b.dataset;
 if(b.closest('aside'))document.body.classList.remove('open'); if(t.ch!=null)go(+t.ch);if(t.src)refs((D.bundles?.[t.src])||[t.src]);if(t.many)refs(t.many.split(','));if(t.pic)view(t.pic);if(t.jump)jump(t.jump);if(t.pool)library(t.pool);if(t.assess)assess(+t.assess);
 if(t.info){let o=currentTile(tiles.find(x=>x.id===t.info));show(o.title,'<p>'+E(o.detail)+'</p><div class="refs">'+sourceList(o.refs)+'</div>')}
 if(t.grid){let o=currentTile(tiles.find(x=>x.id===t.grid));show(o.title,'<p class="fine">'+E(o.note)+'</p>'+figTable(o)+'<div class="refs">'+btn(ico(11)+' CSV','data-export="'+o.id+'"')+btn(ico(11)+' SVG','data-art="'+o.id+'"')+sourceList(o.refs)+'</div>','wide')}
 if(t.export)sendSheet(currentTile(tiles.find(x=>x.id===t.export)));
 if(t.art){const o=currentTile(tiles.find(x=>x.id===t.art));figSave(art(o),o.title+(o.tab?'_'+o.tab:''))}
 if(t.shelf!=null)shelf(+t.shelf,Number(t.vol||0),t.case||'');
 if(t.dir!=null)library('',+t.dir);

});
window.addEventListener('keydown',e=>{if(e.key==='Escape')document.body.classList.remove('open');
 if(dialog.open&&dialog.classList.contains('viewer')&&['ArrowLeft','ArrowRight'].includes(e.key)){e.preventDefault();view(pictures[(pictureIndex+pictures.length+(e.key==='ArrowLeft'?-1:1))%pictures.length]);return}if(dialog.open||e.target.matches('input,select,textarea')||e.ctrlKey||e.metaKey||e.altKey)return;
 if(e.key==='/'){e.preventDefault();library('',2)}if(e.key==='ArrowRight')go(Math.min(7,idx+1));if(e.key==='ArrowLeft')go(Math.max(0,idx-1))});
let frame=false;window.addEventListener('scroll',()=>{if(frame)return;frame=true;requestAnimationFrame(()=>{frame=false;let end=document.documentElement.scrollHeight-innerHeight;$('.progress').style.width=(end>0?scrollY/end*100:100)+'%';if(allchap){let j=scrollY>=end-2?7:all('article').findLastIndex(v=>v.getBoundingClientRect().top<160);if(j>=0&&j!==idx)select(j)}})},{passive:true});
window.addEventListener('hashchange',hash);window.addEventListener('resize',()=>{notice($('main'));renderFocus()});hash()
})();
