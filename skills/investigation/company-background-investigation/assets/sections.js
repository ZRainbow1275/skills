;(()=>{
 const dossier=JSON.parse(document.getElementById('dossierData').textContent);
 const terms=[['收付款与利润',/应收|付款|回款|支付|赊销|现金|净额|收入|利润|财务|营收|负债|损益|减值|分红/],['股权与治理',/股东|受让|董事|持股|增持|减持|控股|投票|股权|任职|审批|架构|转让/],['产品与渠道',/价格|产品|门店|销量|零售|折扣|销售|新品|售后|出货|上架|新品|海外|订单|定价|预售/],['融资与担保',/担保|票息|发行|包销|融资|募资|中票|借款|回售|转售|抵押|质押|持券|负债|债券|申购|贷款/],['交易与项目',/项目|交付|在建|签约|地块|开盘|去化|存量房|收购|招标|供应商|产能|客户|账户|采购/],['风险与争议',/冻结|判决|诉讼|仲裁|逾期|质疑|问询|纠纷|风险|违约|处罚|保全|监管|法院|撤销|差异/]];
 const canon=x=>x.normalize('NFKC').toLowerCase().replace(/\s+/g,'');
 document.querySelectorAll('#reportSections .fo-extra').forEach(host=>{
  if(host.querySelector('.reader-tools'))return;
  let grid=host.querySelector('.block-grid'),cards=[...grid.children],section=dossier.sections.find(s=>s.id===host.closest('section').id);
  if(!section||cards.length<7)return;
  let info=section.blocks.slice(-cards.length),index=info.map((s,i)=>canon([s.title,s.text,...(s.sources||[]),cards[i].textContent].join(' ')));
  const bar=document.createElement('div');bar.className='reader-tools';
  bar.innerHTML='<input type="search" aria-label="检索本节" placeholder="输入关键词或证据编号"><select aria-label="按主题筛选"><option value="">全部主题</option></select><button>清空</button><output aria-live="polite"></output>';
  grid.before(bar);
  const [query,filter,reset,count]=bar.children;
  terms.forEach(([name,re],n)=>{if(index.some(t=>re.test(t)))filter.add(new Option(name,String(n)))});
  const nav=document.createElement('div');nav.className='reader-pages';nav.innerHTML='<button>上一页</button><span aria-live="polite"></span><button>下一页</button>';grid.after(nav);
  let page=0;const [prev,pos,next]=nav.children;
  function draw(scroll=false){
   const words=query.value.trim().split(/\s+/).map(canon),test=terms[Number(filter.value)]?.[1];
   const active=cards.map((x,i)=>i).filter(i=>(filter.value===''||test.test(index[i]))&&words.every(q=>index[i].includes(q)));
   const pages=Math.max(1,Math.ceil(active.length/8));page=Math.min(Math.max(page,0),pages-1);
   const accepted=new Set(active.slice(page*8,page*8+8));cards.forEach((c,i)=>c.hidden=!accepted.has(i));
   count.textContent=active.length?active.length+' 项':'未找到匹配项';nav.hidden=pages<=1;prev.disabled=!page;next.disabled=page+1>=pages;pos.textContent=(page+1)+' / '+pages;
   if(scroll)bar.scrollIntoView({block:'center',behavior:'auto'});
  }
  prev.onclick=()=>{page--;draw(true)};next.onclick=()=>{page++;draw(true)};
  query.oninput=filter.onchange=()=>{page=0;draw()};reset.onclick=()=>{filter.value=query.value='';page=0;draw();query.focus()};draw();
  host.expose = el=>{const card=el.closest('.content-block');if(card&&card.hidden){filter.value=query.value='';page=Math.max(0,Math.floor(cards.indexOf(card)/8));draw()}};
 });
})();
