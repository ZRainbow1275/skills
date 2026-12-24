// The same source key links figures, local copies and public records.
const pictures=Object.keys(D.images),shelfBooks=D.editions||[],shelfTables=D.tables||[];
let pictureIndex=0;
const official=(url,title)=>'<a href="'+E(url)+'" target="_blank" rel="noopener noreferrer">'+E(title)+' ↗</a>';
const shelfLinks=new Map(),shelfReads=new Map();
for(const [id,a] of Object.entries(db)){
 if(!shelfLinks.has(a.url))shelfLinks.set(a.url,[]);
 shelfLinks.get(a.url).push(id)
}
for(const r of D.reads)shelfReads.set(r[5],r);
const mini=id=>{
 const x=D.images[id];
 return btn('<span><img loading="lazy" src="'+E(x.src)+'" alt="'+E(x.alt)+'"></span><small>FIG. '+pad(pictures.indexOf(id)+1)+'　/　'+E(db[x.ref].short||x.ref)+'</small><b>'+E(x.title||x.alt)+'</b>','data-pic="'+E(id)+'"','mini')
};
function locate(a){
 const [quote,length,offset]=D.locators?.[a[6]]||[],links=shelfLinks.get(a[5])||[];
 if(!quote&&length==null&&offset==null&&!links.length)return '';
 return '<div class="locate">'+(quote?'<span>原文定位</span><q>'+E(quote)+'</q>':'')+
  (length!=null?'<small>正文 '+n(length)+' 字符</small>':'')+(offset!=null?'<small>字符偏移 '+n(offset)+'</small>':'')+
  map(links,k=>src(k,'核对 '+k))+official(a[5],'读原文')+'</div>'
}
function refs(ids){
 const keys=[...new Set(ids)].filter(id=>Object.hasOwn(db,id));
 show('核对资料　'+keys.length,map(keys,id=>{
  const a=db[id],pics=pictures.filter(k=>D.images[k].ref===id),read=shelfReads.get(a.url);
  const linked=tiles.filter(o=>o.refs.includes(id));
  return '<section class="entry"><div class="by"><b>'+E(id)+'</b>'+E(a.date)+'　'+E(a.upstream)+'</div><h3>'+official(a.url,a.title)+'</h3><p class="summary">'+E(a.note)+'</p>'+
   (read&&D.locators?.[read[6]]?.[0]?'<div class="locate"><span>原文定位</span><q>'+E(D.locators[read[6]][0])+'</q></div>':'')+
   (pics.length?'<div class="album duo">'+map(pics,mini)+'</div>':'')+
   '<div class="refs">'+map(shelfBooks,(u,i)=>u.ref===id?btn('逐页查看 · '+u.pages.length+' 页','data-shelf="1" data-vol="'+i+'" title="'+E(u.title)+'"'):'')+
   map(shelfTables,(u,i)=>u.ref===id?btn('原表 · '+E(u.title),'data-shelf="2" data-vol="'+i+'"','src'):'')+
   (read?btn('阅读记录','data-shelf="3" data-case="'+E(read[6])+'"','src'):'')+'</div>'+
   (linked.length?'<div class="refs">本期引用'+map(linked,o=>btn(E(o.tag)+ico(14),'data-jump="'+E(o.id)+'" title="'+E(o.title)+'"','src'))+'</div>':'')+'</section>'
 }))
}
function view(id){
 const a=D.images[id],L=pictures.length;
 if(!a||!L)return;
 pictureIndex=pictures.indexOf(id);
 const step=(d,label)=>L>1?btn(ico(d<0?15:13),'data-pic="'+E(pictures[(pictureIndex+L+d)%L])+'" aria-label="'+label+'"'):'';
 const ext=a.src.slice(11,a.src.indexOf(';')).replace('jpeg','jpg');
 const file=a.filename||a.file||('FIG-'+pad(pictureIndex+1)+'.'+ext);
 show(pad(pictureIndex+1)+' / '+L+'　'+(a.title||a.alt),'<div class="vnav">'+step(-1,'上一张')+btn(ico(0)+' 图库','data-shelf="0"')+step(1,'下一张')+
  '<a class="chip" download="'+E(file)+'" href="'+E(a.src)+'">'+ico(11)+' 保存原图</a>'+src(a.ref,'图源')+'</div>'+
  btn('<img src="'+E(a.src)+'" alt="'+E(a.alt)+'">','id="zoom" aria-label="切换原图尺寸" aria-pressed="false"','')+
  '<p>'+E(a.credit)+'　·　点击图片缩放'+(L>1?'，方向键翻页':'')+'</p>','viewer');
 $('#zoom',inside).onclick=e=>e.currentTarget.setAttribute('aria-pressed',String($('#zoom img',inside).classList.toggle('bigger')))
}
function shelf(m=0,v=0,filter=''){
 const books=shelfBooks,tables=shelfTables,figs=tiles.filter(o=>o.kind==='explore'||chartTypes.has(o.kind)).map(currentTile);
 const unlinked=Object.entries(db).filter(([,a])=>!shelfReads.has(a.url)).map(([id,a])=>[a.date,a.upstream,'图表出处',a.title,a.note,a.url,id]);
 const evidence=D.reads.concat(unlinked);
 const tabs=[
  ['随刊图片',pictures,'搜索图题、署名或出处'],
  ['分册报告',books,'搜索报告、日期或机构'],
  ['统计原表',tables,'搜索表名、列名或行内容'],
  ['证据记录',evidence,'搜索题名、机构、编号、发现或原句'],
  ['图表数据',figs,'搜索图题、字段、数值或出处']
 ];
 if(!tabs[m]?.[1].length)m=tabs.findIndex(t=>t[1].length);
 if(m<0){library();return}
 const [label,items,hint]=tabs[m],size=15;
 const nav=map(tabs,([title,arr],i)=>arr.length?btn(title+' '+n(arr.length),'data-shelf="'+i+'" aria-pressed="'+(i===m)+'"',i===m?'active':''):'');
 show('原件馆','<div class="snav">'+nav+btn('出处索引 '+ico(14),'data-dir="1"','')+'</div>'+
  '<div class="tools"><input type="search" class="field" aria-label="'+hint+'" placeholder="'+hint+'">'+btn('清空','data-shelf-clear')+btn(ico(11)+' <span>导出索引</span>','data-shelf-download')+'</div><div data-shelf-results style="overflow-wrap:anywhere"></div>','wide shelves');
 const input=$('input',inside),out=$('[data-shelf-results]',inside),save=$('[data-shelf-download]',inside);
 const meta=id=>{const a=db[id];return [id,a.short,a.upstream,a.title,a.date,a.note].join(' ')};
 const locator=r=>D.locators?.[r[6]]||[];
 const keys=items.map(x=>{
  if(m===0){const a=D.images[x];return norm([x,a.title,a.alt,a.credit,meta(a.ref)].join(' '))}
  if(m===3)return norm([...x,locator(x)[0],...(shelfLinks.get(x[5])||[]).map(meta)].join(' '));
  if(m===4)return norm([x.title,x.note,x.tab,x.tag,x.cols,x.labels,x.rows,x.refs.map(meta)].join(' '));
  return norm([x.title,x.date,x.note,x.cols,meta(x.ref)].join(' '))
 });
 let page=0,exportRows=[],filename='';
 input.value=filter;
 function draw(){
  const q=norm(input.value),hits=[];
  items.forEach((x,i)=>{
   const full=!q||keys[i].includes(q),rows=m===2?(full?x.rows:x.rows.filter(r=>norm(r.join(' ')).includes(q))):null;
   if(full||rows?.length)hits.push({x,i,rows})
  });
  const count=n(hits.length)+' / '+n(items.length),visible=hits.slice(page*size,(page+1)*size);
  const pages=hits.length>size?pager(page,size,hits.length):'';
  let body='',intro=label+'　'+count,action='导出索引';
  save.disabled=!hits.length;filename=D.title+'_'+label;
  if(!hits.length)body='<p class="caption">没有匹配项。清空搜索后可查看全部记录。</p>';
  else if(m===0){
   body='<div class="album"'+(hits.length===1?' style="grid-template-columns:minmax(0,480px)"':'')+'>'+map(visible,({x})=>mini(x))+'</div>';
   exportRows=[['图号','图题','署名','出处','原件链接'],...hits.map(({x,i})=>{const a=D.images[x];return [pad(i+1),a.title||a.alt,a.credit,a.ref,db[a.ref].url]})]
  }else if(m===1||m===2){
   const {x,i,rows}=hits.find(h=>h.i===v)||hits[0],a=db[x.ref];
   body=(hits.length>1?'<div class="volumes">'+map(hits,h=>btn('<small>'+E(h.x.date||db[h.x.ref].date)+'　／　'+(m===1?n(h.x.pages.length)+' 页':n(h.rows.length)+' 行')+'</small><b>'+E(h.x.title)+'</b>','data-shelf="'+m+'" data-vol="'+h.i+'" data-case="'+E(input.value)+'" aria-pressed="'+(h.i===i)+'"',h.i===i?'vol active':'vol'))+'</div>':'')+
    '<div class="rack"><div><h3>'+E(x.title)+'</h3><p>'+E(x.date||a.date)+'　'+E(a.upstream)+'　'+src(x.ref,'核对出处')+'</p></div>'+official(x.url||a.url,m===1?'阅读整份报告':'查看原表')+'</div>';
   filename=x.title;
   if(m===1){
    action='导出逐页链接';
    const pics=pictures.filter(k=>D.images[k].ref===x.ref);
    body+='<p class="fine">共 '+n(x.pages.length)+' 页，点击页码联网查看。</p><div class="folio">'+map(x.pages,(u,j)=>official(u,'P. '+pad(j+1)))+'</div>'+
     (pics.length?'<h3 class="subhd">随刊收录 · 离线可读</h3><div class="album">'+map(pics,mini)+'</div>':'');
    exportRows=[['报告','日期','页序','页面链接','报告链接'],...x.pages.map((u,j)=>[x.title,x.date,j+1,u,x.url])]
   }else{
    action='导出 '+n(rows.length)+' 行';
    body+=(x.note?'<p class="fine">'+E(x.note)+'</p>':'')+'<div class="scroll max"><table class="data nft" aria-label="'+E(x.title)+'"><thead><tr>'+map(x.cols,c=>'<th scope="col">'+E(c)+'</th>')+'</tr></thead><tbody>'+
     map(rows,r=>'<tr>'+map(r,(c,j)=>'<td'+(typeof c==='string'&&c.length>16?' style="white-space:normal;min-width:9em;max-width:'+(j?'26':'10')+'em"':'')+'>'+E(c)+'</td>')+'</tr>')+'</tbody></table></div>';
    exportRows=[x.cols.concat('原件链接'),...rows.map(r=>r.concat(a.url))]
   }
  }else if(m===3){
   body=map(visible,({x:r,i})=>'<details class="casefile"'+(hits.length===1||i===visible[0].i?' open':'')+'><summary><span>'+E(r[0])+'　'+E(r[1])+'</span><b>'+E(r[3])+'</b></summary><div><p class="fine">'+E(r[2])+'　·　'+E(r[6])+'</p><p>'+E(r[4])+'</p>'+
    (i<D.reads.length?locate(r):src(r[6],'核对出处'))+((i>=D.reads.length||!shelfLinks.has(r[5])&&!locator(r).length)?'<p>'+official(r[5],'读原文')+'</p>':'')+'</div></details>');
   exportRows=[['日期','来源','主题','题名','发现或说明','原件链接','编号','原文定位','字符数','偏移'],...hits.map(({x:r,i})=>{const l=i<D.reads.length?locator(r):[];return r.concat([l[0],l[1],l[2]])})]
  }else{
   intro+='　·　按当前视图导出'+btn('全部底表 '+ico(13),'data-shelf-base','src');
   body=map(visible,({x:o})=>'<section class="entry"><h3>'+E(o.title)+'</h3><p class="fine">'+(o.tab?E(o.tab)+'　':'')+n(o.rows.length)+' 行　'+E(o.note)+'</p><div class="refs">'+btn('查看图表 '+ico(14),'data-jump="'+E(o.id)+'"','src')+btn(ico(11)+' CSV','data-export="'+E(o.id)+'"','src')+(chartTypes.has(o.kind)?btn(ico(11)+' SVG','data-art="'+E(o.id)+'"','src'):'')+sourceList(o.refs)+'</div></section>');
   exportRows=[['图题','视图','行数','说明','原件链接'],...hits.map(({x:o})=>[o.title,o.tab,o.rows.length,o.note,o.refs.map(k=>db[k].url).join(' ')])]
  }
  $('span',save).textContent=action;
  out.innerHTML='<div class="rsum" role="status">'+intro+'</div>'+pages+body+(pages&&visible.length>5?pages:'');
  all('[data-more]',out).forEach(b=>b.onclick=()=>{page+=+b.dataset.more;draw();inside.scrollTop=0});
  const base=$('[data-shelf-base]',out);if(base)base.onclick=()=>$('#base').click();
  notice(out)
 }
 input.oninput=()=>{page=0;draw()};
 $('[data-shelf-clear]',inside).onclick=()=>{input.value='';input.oninput();input.focus()};
 save.onclick=()=>download(filename,exportRows);
 draw()
}
