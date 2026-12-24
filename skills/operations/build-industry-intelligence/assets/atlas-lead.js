// Every plot reads rows from a validated data view. No decorative sample points.
function snapshot(o,v=0){return o.views?{...o,...o.views[v]}:o}
function marker(route){
 const target=tiles.find(o=>o.id===route);
 return '<span class="target-symbol">'+ico(target?({matrix:0,chart:1,explore:17,part:3,timeline:16,replay:6,scenario:4}[target.kind]??1):10)+'<small>'+E(target?.tag||'查原件')+'</small></span>'
}
function indicator(a,j,route){
 const spec=a.metricPlots?.[j]||{},id=spec.tile||route,raw=tiles.find(r=>r.id===id);
 if(!raw)return '';
 const o=snapshot(raw,spec.view||0),rows=o.rows||[],val=Number(String(a.metrics[j][0]).replace(/[,，\s]/g,'').replace('−','-').match(/[-+]?\d*\.?\d+/)?.[0]??NaN);
 const shape=(code,msg)=>'<svg class="microplot" viewBox="0 0 106 48" role="img" aria-label="'+E(msg)+'"><title>'+E(msg)+'</title>'+code+'</svg>';
 const custom=!!spec.tile;
 if(o.kind==='cloud'&&!spec.series){
  const groups=['down','up','flat'],ns=groups.map((g,i)=>rows.filter(r=>Math.sign(r[2]-r[1])===([-1,1,0][i])).length);
  let k=custom?groups.indexOf(spec.direction):ns.indexOf(val);
  if(k<0||(!custom&&ns.lastIndexOf(val)!==k))return '';
  let p=ns[k]/rows.length,col=[R,T,B][k],name=['下降','上升','持平'][k],msg=o.tag+' · '+name+' '+ns[k]+' / '+rows.length+'（'+n(p*100,1)+'%）';
  return shape('<circle cx="79" cy="24" r="18" stroke="#dceae9" stroke-width="8" fill="none"/><circle cx="79" cy="24" r="18" pathLength="100" stroke="'+col+'" stroke-width="8" stroke-dasharray="'+p*100+' 100" fill="none" transform="rotate(-90 79 24)"/>',msg)
 }
 let series=spec.series??0,row=spec.row??0,items,desc=o.tag,mode='bars',unit=o.unit||o.suffix||'';
 if(o.kind==='matrix'){
  if(!custom){let candidates=rows.filter(r=>r.at(-1)===val);if(candidates.length!==1)return '';row=rows.indexOf(candidates[0])}
  items=rows[row].slice(1);desc+=' · '+rows[row][0]+' · '+o.cols.slice(1).join(' / ')
 }else if(o.kind==='chart'){
  if(!custom){const match=rows.at(-1).slice(1).map((z,i)=>z===val?i:-1).filter(i=>i>=0);if(match.length!==1)return '';series=match[0]}
  items=rows.map(r=>r[series+1]);mode='line';desc+=' · '+o.labels[series]+' · '+rows[0][0]+' 至 '+rows.at(-1)[0]
 }else if(o.kind==='bars'||o.kind==='bridge'){
  if(!custom&&!(o.kind==='bridge'&&rows.at(-1)[2]&&rows.at(-1)[1]===val))return '';
  const parts=rows.filter(r=>o.kind!=='bridge'||!r[2]);items=parts.map(r=>r[1]);desc+=' · '+parts.slice(0,16).map(r=>r[0]).join(' / ')
 }else if(o.kind==='change'&&custom){items=rows[row].slice(1,3);desc+=' · '+rows[row][0]+' · '+o.labels.join(' / ')}
 else if(o.kind==='part'&&custom){
  const z=rows[row][1],s=z.reduce((x,y)=>x+y,0);let out='',x=2;z.forEach((v,i)=>{let dx=v/s*102;out+=box(x,15,dx,18,C[i]);x+=dx});
  return shape(out,desc+' · '+rows[row][0]+' · '+o.labels.map((a,i)=>a+' '+n(z[i])+unit).join(' / '))
 }else return '';
 if(items.length<2||items.every(z=>z==null))return '';
 const cut=mode==='line'?36:16;
 if(items.length>cut){if(mode==='bars')return '';items=items.slice(-cut);desc+=' · 最近 '+cut+' 期'}
 const vals=items.filter(z=>z!=null),threshold=spec.reference;
 if(!vals.length)return '';
 if(mode==='bars')vals.push(0);
 if(Number.isFinite(threshold))vals.push(threshold);
 const lo=Math.min(...vals),hi=Math.max(...vals),y=z=>hi===lo?24:43-38*(z-lo)/(hi-lo);
 const dx=100/items.length;let out='',prev;
 for(const [i,z]of items.entries()){
  if(z==null){prev=null;continue}
  let x=3+dx*(i+.5),yy=y(z);
  if(mode==='line'){
   if(prev)out+=line(...prev,x,yy,T,2.3,i>=o.forecast?'stroke-dasharray="3 2"':'');
   out+=pt(x,yy,i===items.length-1?3:1.55,T);prev=[x,yy]
  }else{let col=o.div||o.kind==='bridge'?gcol(z):i===items.length-1?B:'#94bcc6';out+=box(x-dx*.31,Math.min(y(0),yy),dx*.62,Math.max(1,Math.abs(y(0)-yy)),col)}
 }
 if(mode==='bars')out+=line(2,y(0),104,y(0),'#afc6ca');
 if(Number.isFinite(threshold))out+=line(2,y(threshold),104,y(threshold),R,1.4,'stroke-dasharray="3 3"');
 return shape(out,desc+' · '+items.map(x=>n(x,3)).join(' / ')+unit+(Number.isFinite(threshold)?' · 参考线 '+n(threshold):''))
}
function coverCard(a){
 const id=a.cover,photo=id?D.images[id]:null;
 if(photo)return btn('<img src="'+photo.src+'" alt="'+E(photo.alt)+'"><small>'+E(photo.title||'查看原图')+ico(14)+'</small>','data-pic="'+E(id)+'" aria-label="查看原图 '+E(photo.alt)+'"','heroimage');
 const first=a.tiles.find(t=>chartTypes.has(t.kind)&&t.rows.length<=8)||a.tiles.find(t=>chartTypes.has(t.kind)),o=snapshot(first);
 return '<div class="showcase"><button type="button" class="prompt" data-jump="'+E(o.id)+'"><span><small>01　/　'+E(o.tag)+'</small><b>'+E(o.title)+'</b></span>'+ico(14)+'</button><div class="chart leadplot" aria-hidden="true" inert></div><small>'+E(o.note)+'</small></div>'
}
function renderFocus(){
 const focus=$('#ch0 .leadplot');if(!focus)return;
 let t=chaps[0].tiles.find(t=>t.id===$('.showcase [data-jump]').dataset.jump),o=currentTile(t);
 const source=$('#'+o.id+' .chart'),parent=focus.parentElement;
 focus.innerHTML=source.innerHTML;
 all('.drill,.xlabel,.micro',focus).forEach(el=>el.remove());
 all('[id],[data-tip],[data-src],[data-cell],[tabindex]',focus).forEach(el=>{for(let k of ['id','data-tip','data-src','data-cell','tabindex'])el.removeAttribute(k)});
 $('b',parent).textContent=o.title;$(':scope>small',parent).textContent=o.note;
 const w=focus.clientWidth,h=focus.clientHeight;if(!w||!h)return;
 const sheet=document.createElement('div');sheet.className='snapshot';sheet.append(...focus.childNodes);focus.append(sheet);
 const width=Math.max(395,w,...all('.scroll,.svwrap',sheet).map(s=>s.scrollWidth));sheet.style.width=width+'px';
 const scale=Math.min(1,w/width,h/sheet.offsetHeight);
 if(scale<0.52){
  sheet.remove();
  let short=o.take||o.note;
  focus.innerHTML='<div class="summary-graphic">'+ico(1)+'<b>'+E(short)+'</b></div>';
  if(short===o.note)$(':scope>small',parent).textContent='';
 }else{sheet.style.transform='scale('+scale+')';sheet.style.left=(w-width*scale)/2+'px';sheet.style.top=(h-sheet.offsetHeight*scale)/2+'px'}
}
function chapter(a,i){
 const m=a.title.split('|'),cover=!i;
 return '<article id="ch'+i+'" hidden><section class="hero '+(cover?a.cover?'cover':'leadchart':'topic')+'">'+(cover?coverCard(a):'<span class="no" aria-hidden="true">'+pad(i+1)+'</span>')+
 '<div class="copy"><div class="sup">'+E(a.label)+' <i></i> '+E(D.issue)+'</div><h1>'+E(m[0])+(m[1]?'<em>'+E(m.slice(1).join(' '))+'</em>':'')+'</h1><p>'+E(a.lead)+'</p>'+btn('<b>行动</b>'+E(a.action)+ico(14),'data-assess="'+i+'"','take')+'</div></section>'+
 '<div class="facts">'+map(a.metrics,([v,k,ref,route],j)=>btn('<div><strong>'+E(v)+ico(14)+'</strong><span>'+E(k)+'</span></div>'+(indicator(a,j,route)||marker(route)),route?'data-jump="'+E(route)+'"':'data-src="'+E(ref)+'"','fact'))+'</div>'+
 '<div class="toc">'+map(a.tiles,o=>btn(E(o.tag),'data-jump="'+o.id+'"',''))+'</div><div class="tiles">'+map(a.tiles,(o,j)=>tile(o,j,i))+'</div><div class="end"><span>'+pad(i+1)+' / '+pad(chaps.length)+'　'+E(a.label)+'</span>'+btn(E(chaps[(i+1)%chaps.length].label)+ico(13),'data-ch="'+(i+1)%chaps.length+'"','')+'</div></article>'
}
