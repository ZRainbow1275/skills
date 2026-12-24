const chartTypes=new Set(['chart','change','cloud','part','bridge','bars','matrix']);
const fFont='"Helvetica Neue", Arial, "PingFang SC", "Microsoft YaHei", "Noto Sans CJK SC", sans-serif';
const measure=document.createElement('canvas').getContext('2d');
function art(o){
 const caption=o.printNote??o.note??'';
 // Rebuild the selected view in isolation, without opening a chapter or switching its tabs.
 const el=document.createElement('div');el.innerHTML=draws[o.kind](o);
 const where=chaps.findIndex(c=>c.tiles.some(t=>t.id===o.id)),chapter=chaps[where],seq=chapter?.tiles.findIndex(t=>t.id===o.id)+1;
 const ink='#123346',sub='#455f71',M=52;
 const plot=$('svg.sv',el),cells=all('[data-cell]',el);
 const W=Math.max(1240,plot?Math.ceil(plot.viewBox.baseVal.width*1.15)+2*M:0),w=W-M*2;
 let y=0,body='';
 const len=(s,f=22,b=500)=>{measure.font=b+' '+f+'px '+fFont;return measure.measureText(String(s)).width};
 const tx=(x,y,s,f=22,b=500,c=ink,al='start',max=w)=>'<text x="'+x+'" y="'+y+'" font-size="'+Math.min(f,f*max/(len(s,f,b)||1))+'" font-weight="'+b+'" fill="'+c+'" text-anchor="'+al+'">'+E(s)+'</text>';
 const wrap=(s,f=22,b=500,max=w)=>{let a=[''];for(let t of Array.from(String(s))){if(t==='\n'){a.push('');continue}if(len(a.at(-1)+t,f,b)>max)a.push('');a[a.length-1]+=t}return a};
 const stamp=[chapter?pad(where+1)+' / '+pad(seq)+'    '+chapter.label:'',o.tab].filter(Boolean).join('   ·   ');
 const mast=[D.title,D.issue].filter(Boolean).join('    /    ');
 const stacked=len(mast,23,700)+len(stamp,21)+72>w;
 const left=wrap(mast,23,700,w-30),right=wrap(stamp,21,500,w-30);
 const top=72+(stacked?left.length+right.length-1:0)*32;
 body+=box(0,0,W,top,'#0d3041')+box(M,24,6,24,'#88e1ce');
 left.forEach((t,j)=>body+=tx(M+25,46+32*j,t,23,700,'#fff'));
 right.forEach((t,j)=>body+=tx(W-M,45+32*(j+(stacked?left.length:0)),t,21,500,'#a4eddd','end'));
 y=top+62;for(const t of wrap(o.title,38,700)){body+=tx(M,y,t,38,700);y+=48}
 const unit=o.unit||o.suffix||'';
 const note=[caption,unit&&!caption.includes(unit)?'单位 · '+unit:''].filter(Boolean).join('    ');
 if(note)for(const l of wrap(note)){body+=tx(M,y,l,22,500,sub);y+=31}
 y+=14;
 let px=M;
 for(const k of all('.legend .key',el)){let t=k.textContent.trim(),c=$('i',k).style.backgroundColor;
  if(px>M&&px+len(t,20)+30>W-M){px=M;y+=34}
  body+=box(px,y-14,15,15,c)+tx(px+24,y,t,20,500,sub,'start',W-M-px-24);px+=len(t,20)+54
 }
 if(px!==M)y+=36;
 if(plot){
   const s=plot,{width:a,height:b}=s.viewBox.baseVal,sc=Math.min(w/a,Math.max(1.25,1200/b));
   for(const z of s.querySelectorAll('text')){const bold=z.classList.contains('bold');z.setAttribute('font-size',bold?13:z.classList.contains('axislabel')?11:12.5);z.setAttribute('font-weight',bold?700:500);z.setAttribute('fill',bold?ink:sub)}
   for(const z of s.querySelectorAll('*'))for(const k of [...z.attributes])if(k.name.startsWith('data-')||['class','role','tabindex','aria-label'].includes(k.name))z.removeAttribute(k.name);
   body+='<g transform="translate('+((W-a*sc)/2)+' '+y+') scale('+sc+')">'+s.innerHTML.replaceAll('&nbsp;','&#160;')+'</g>';y+=b*sc;
 }else if(o.kind==='bars'){
  const values=o.rows.map(r=>r[1]).filter(Number.isFinite);
  const hi=Math.max(0,...values),lo=Math.min(0,...values),x=v=>M+303+(v-lo)/(hi-lo||1)*(w-530);
  for(const [j,[k,v,z]] of o.rows.entries()){
   const c=o.div?gcol(v):j===0?T:B,labels=wrap(k,22,600,280),nums=wrap(z??n(v),23,700,205);
   const h=24+30*Math.max(labels.length,nums.length),mid=y+h/2;
   labels.forEach((t,i)=>body+=tx(M,mid+8+30*(i-(labels.length-1)/2),t,22,600));
   body+=box(x(lo),mid-12,w-530,24,'#eff4f6')+line(x(0),mid-19,x(0),mid+19,'#98b1bb',2);
   if(v!=null)body+=box(Math.min(x(v),x(0)),mid-12,Math.abs(x(v)-x(0)),24,c);
   nums.forEach((t,i)=>body+=tx(W-M,mid+8+30*(i-(nums.length-1)/2),t,23,700,c,'end'));
   y+=h
  }
 }else if(o.kind==='matrix'){
  // Split wide matrices into bands, repeat row keys, and size rows for wrapped labels.
  const first=Math.min(302,Math.max(165,...o.rows.map(r=>len(r[0],21,600)+18)));
  const count=o.cols.length-1,preferred=cells.reduce((m,a)=>Math.max(m,Math.min(195,len(a.textContent,20,600)+20)),88);
  const limit=Math.max(1,Math.floor((w-first)/preferred));
  for(let start=0;start<count;start+=limit){
   const end=Math.min(start+limit,count),dw=(w-first)/(end-start);
   function row(k,values,header){
    const lines=[wrap(k,20,600,first-18),...values.map(a=>wrap(header?a:a.textContent,20,600,dw-15))];
    const h=Math.max(...lines.map(a=>a.length))*26+23;
    lines.forEach((ls,i)=>{
     const x=i?M+first+(i-1)*dw:M,a=values[i-1];
     if(!header&&i)body+=box(x+2,y,dw-4,h-4,a.style.getPropertyValue('--bg')||'#eef2f5');
     const color=header?sub:i?a.style.getPropertyValue('--fg')||ink:ink;
     ls.forEach((t,j)=>body+=tx(i?x+dw/2:x,y+h/2+5+26*(j-(ls.length-1)/2),t,20,600,color,i?'middle':'start'))
    });
    y+=h
   }
   if(start)y+=24;
   row(o.cols[0],o.cols.slice(start+1,end+1),true);
   o.rows.forEach(([k],j)=>{
    if(j&&j%22===0)row(o.cols[0],o.cols.slice(start+1,end+1),true);
    row(k,cells.slice(j*count+start,j*count+end),false)
   })
  }
 }else if(o.kind==='part'){
   for(const [i,[k,z]] of o.rows.entries()){
    let sum=z.reduce((a,b)=>a+b,0),x=M;body+=tx(M,y+21,k,21,600,ink,'start',w*.65)+tx(W-M,y+21,o.totals?.[i]??n(sum)+(o.unit||''),20,500,sub,'end',w*.33);y+=32;
    z.forEach((v,j)=>{let dx=w*v/(sum||1);if(dx>0)body+=box(x,y,Math.max(1,dx-1),39,C[j]);if(dx>40)body+=tx(x+dx/2,y+27,n(v),20,650,'white','middle',dx-6);x+=dx});y+=57
   }
 }
 y+=18;
 if(o.take){
  let rows=wrap(o.take,23,600,w-52);body+=box(M,y,w,rows.length*35+28,'#e9f5f2')+box(M,y,6,rows.length*35+28,T);y+=40;
  for(const row of rows){body+=tx(M+24,y,row,23,600,'#075f56');y+=35}y+=15
 }
 const refs=[...new Set(o.refs.map(k=>db[k]?.upstream||db[k]?.short||k))].join(' / ');
 y+=18;
 body+=line(M,y,W-M,y,'#dbe8ec',2);
 const labels=wrap('资料  /  '+refs,19,500,w-270),brand=wrap(D.brand,17,700,240);
 labels.forEach((t,i)=>body+=tx(M,y+42+27*i,t,19,500,sub));
 brand.forEach((t,i)=>body+=tx(W-M,y+42+27*i,t,17,700,T,'end'));
 const H=Math.ceil(y+45+27*Math.max(labels.length,brand.length));
 return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 '+W+' '+H+'" width="'+W+'" height="'+H+'" font-family="'+E(fFont)+'"><title>'+E(o.title)+'</title><desc>'+E(note)+'</desc><rect width="100%" height="100%" fill="white"/>'+body.replace(/[\x00-\x08\x0b\x0c\x0e-\x1f]/g,'')+'</svg>'
}
function figName(name){
 return Array.from(String(name||'图表').replace(/[\\/:*?"<>|\u0000-\u001f]+/g,'_')).slice(0,78).join('').trim()||'图表'
}
function figSave(s,name){
 const a=document.createElement('a'),u=URL.createObjectURL(new Blob([s],{type:'image/svg+xml;charset=utf-8'}));
 a.href=u;a.download=figName(name)+'.svg';a.click();setTimeout(()=>URL.revokeObjectURL(u),5000)
}
// Build the human-readable table and spreadsheet from the same raw values.
// A blank measurement stays empty in CSV. A display label never replaces a number.
function figRows(o,links=false){
 const kind=o.kind,unit=o.unit||o.suffix||'',measured=t=>unit&&!String(t).includes(unit)?t+'（'+unit+'）':t;
 let head,read=r=>r.slice(0,head.length);
 switch(kind){
  case 'bridge':head=['项目',measured('数值'),'行类型'];read=([k,v,t])=>[k,v,t?'总量':'变动'];break;
  case 'change':head=['项目',...o.labels.map(measured),'变化'];read=([k,a,b,d])=>[k,a,b,d??(a==null||b==null?null:+(b-a).toPrecision(14))];break;
  case 'bars':head=['项目',measured('数值'),'展示值'];read=([k,v,z])=>[k,v,z??v];break;
  case 'part':head=['项目',...o.labels.map(measured),measured('合计')];read=([k,a])=>[k,...a,a.some(v=>v==null)?null:+a.reduce((u,v)=>u+v,0).toPrecision(14)];break;
  case 'chart':case 'cloud':head=[kind==='cloud'?'对象':'期间',...o.labels.map(measured)];break;
  default:head=o.cols.map((t,j)=>j&&kind==='matrix'?measured(t):t)
 }
 const url=id=>db[id]?.url||'';
 const byCell=links&&kind==='matrix'&&o.cells?.some(a=>a.some(Boolean));
 const rows=o.rows.map((r,i)=>{
  const data=read(r,i);
  if(links){
   const id=o.rowRefs?.[i]||(['bars','cloud'].includes(kind)&&r[3]);
   const refs=id?url(id):[...new Set((o.refs||[]).map(url).filter(Boolean))].join(' ');
   if(byCell)head.slice(1).forEach((_,j)=>data.push(url(o.cells[i]?.[j])||refs));
   else data.push(refs)
  }
  return data
 });
 return [links?head.concat(byCell?head.slice(1).map(k=>k+' · 原件链接'):['原件链接']):head,...rows]
}
function figTable(o){
 const [head,...rows]=figRows(o);
 return '<div class="scroll max"><table class="data"><caption>'+E([o.title,o.tab].filter(Boolean).join(' · '))+'</caption><thead><tr>'+map(head,t=>'<th scope="col">'+E(t)+'</th>')+'</tr></thead><tbody>'+map(rows,([k,...a])=>'<tr><th scope="row">'+E(k)+'</th>'+map(a,v=>'<td>'+E(v)+'</td>')+'</tr>')+'</tbody></table></div>'
}
function sendSheet(o){
 download(figName([o.title,o.tab].filter(Boolean).join('_')),figRows(o,true))
}
