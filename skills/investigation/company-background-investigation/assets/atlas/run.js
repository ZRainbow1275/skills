  let usingKeys=false;
  function draw(motion=false){
    W=getwidth();if(W<200)return;
    compact=W<690;small=W<460;
    const animate=motion&&!window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const positions=animate?new Map(Array.from(stage.querySelectorAll('[data-node]')).map(b=>[b.dataset.node,b.getBoundingClientRect()])):null;
    project();chrome();
    if(frameCount>1)paging(local,state.frame,frameCount,'frame');
    stage.replaceChildren();
    root.setAttribute('aria-label','企业关系分析工作台 · '+meta.title);
    root.dataset.view=state.tree?'flow':state.view;
    stage.dataset.view=state.tree?'flow':state.view;
    stage.dataset.node=state.node||'';stage.dataset.edge=state.edge||'';stage.dataset.source=state.source||'';
    if(state.tree)flow(state.focus,graph.links);
    else if(state.view==='slice')sectionView();
    else if(state.view==='trace')trace();
    else if(state.view==='net')organic();
    else board();
    panels();
    if(animate){
      for(const b of stage.querySelectorAll('[data-node]')){
        const p=positions.get(b.dataset.node);if(!p)continue;
        const q=b.getBoundingClientRect(),dx=p.left+p.width/2-q.left-q.width/2,dy=p.top+p.height/2-q.top-q.height/2;
        if(Math.abs(dx)+Math.abs(dy)>4)b.animate([{transform:'translate('+dx+'px,'+dy+'px)'},{transform:'none'}],{duration:250,easing:'cubic-bezier(.2,.65,.3,1)'})
      }
      for(const zone of stage.querySelectorAll('[data-zone]')){
        if(state.view==='slice'&&!state.tree)zone.animate([{transform:'translateY('+((2-Number(zone.dataset.zone))*14)+'px)'},{transform:'none'}],{duration:250,easing:'ease-out'})
      }
    }
  }
  const listen=(target,event,cb)=>target.addEventListener(event,cb);
  listen(root,'atlas:locate',event=>{
    const {id,sourceId}=event.detail||{};
    if(!N.has(id))return;
    popClose();selectNode(id,true);draw();
    if(sourceId&&S.has(sourceId)){
      const edge=graph?.pool.find(e=>incident(e,id)&&e.evidence.some(v=>v.source===sourceId));
      if(edge){selectEdge(edge.id,sourceId);draw()}
    }
  });
  listen(root,'pointerdown',()=>{usingKeys=false});
  listen(root,'click',ev=>{
    const b=ev.target.closest('[data-op]');
    if(b&&!b.disabled){dispatch(b.dataset.op);return}
    if(pop&&!tray.contains(ev.target))popClose(true)
  });
  listen(root,'input',ev=>{if(ev.target===el('find')){term=ev.target.value;matchpage=0;matches()}});
  listen(root,'keydown',ev=>{
    usingKeys=true;
    if(ev.key==='Escape'){
      ev.preventDefault();ev.stopPropagation();
      if(pop)popClose(true);else if(state.ledger)dispatch('ledger-close');else if(state.open)dispatch('details');else if(stack.length)dispatch('back');else dispatch('clear');
      return
    }
    if(pop&&ev.key==='Tab'){
      const controls=[...tray.querySelectorAll('input,button:not([disabled])')];
      if(ev.shiftKey&&ev.target===controls[0]||!ev.shiftKey&&ev.target===controls.at(-1)){
        ev.preventDefault();controls[ev.shiftKey?controls.length-1:0].focus()
      }
    }
    if(!pop)return;
    if(ev.key==='Enter'&&!ev.isComposing){
      if(ev.target===el('find')){ev.preventDefault();el('matches').querySelector('button.ix-option:not(:disabled)')?.click()}
      if(ev.target===el('day')){ev.preventDefault();dispatch('setday')}
    }
    if((ev.key==='ArrowDown'||ev.key==='ArrowUp')&&el('matches')){
      ev.preventDefault();
      const options=[el('find'),...el('matches').querySelectorAll('button.ix-option:not(:disabled)')];
      options[(options.indexOf(ev.target)+(ev.key==='ArrowUp'?-1:1)+options.length)%options.length].focus()
    }
  });
  draw();
  const resize=new ResizeObserver(()=>requestAnimationFrame(()=>{if(getwidth()!==W){popClose();draw()}}));resize.observe(stage);
