(() => {
'use strict';
const one = (q, el = document) => el.querySelector(q);
const all = (q, el = document) => Array.from(el.querySelectorAll(q));
const input = one('#search'), count = one('#count'), dialog = one('dialog');
const explorers = all('.explorer');
const buttons = all('nav a');
const clean = s => s.normalize('NFKC').toLocaleLowerCase().replace(/−/g,'-').replace(/[,，\s]/g,'');
const index = all('[data-hit]').map(el => [el,clean(el.textContent+' '+all('img',el).map(x=>x.alt).join(' '))]);
let hits = [], active = -1;
function clearHits() {
  if (hits[active]) hits[active].classList.remove('found');
  active = -1; hits = []; count.textContent = ''; input.value = '';
}
function filter(root) {
  let total = 0;
  const market = one('.market',root).value, rating = one('.rating',root)?.value || '';
  for (const row of all('.group',root)) {
    const cards = all('.creative',row);
    for (const card of cards) card.hidden = !!rating && card.dataset.rating !== rating;
    row.hidden = (!!market && row.dataset.market !== market) || (cards.length > 0 && cards.every(c=>c.hidden));
    if (!row.hidden) total += cards.length ? cards.filter(c=>!c.hidden).length : all('tbody tr',row).length;
  }
  one('output',root).textContent = '显示 '+total+' 项';
}
function reveal() {
  for (const root of explorers) {
    for (const el of all('.market,.rating',root)) el.selectedIndex = 0;
    filter(root);
  }
}
for (const root of explorers) {
  const choose = one('.market',root);
  for (const s of new Set(all('.group',root).map(el=>el.dataset.market))) choose.add(new Option(s,s));
  for (const el of all('.market,.rating',root)) el.onchange = () => {clearHits(); filter(root);};
  one('.clear',root).onclick = () => {
    clearHits();
    for (const el of all('.market,.rating',root)) el.selectedIndex = 0;
    filter(root);
  };
  filter(root);
}
for (const sel of all('.sort')) sel.onchange = () => {
  const card = sel.closest('.group'), tbody = one('tbody',card), key = sel.value;
  const sign = card.dataset.kind==='rank' && key!=='delta' ? 1 : -1;
  const rows = all('tr',tbody).sort((a,b) => {
    const x = a.dataset[key], y = b.dataset[key];
    if (x===undefined || y===undefined) return Number(x===undefined)-Number(y===undefined);
    return sign*(Number(x)-Number(y));
  });
  for (const row of rows) tbody.append(row);
  one('.scroll',card).scrollTop = 0;
};
function go(step) {
  if (!hits.length) return;
  if (hits[active]) hits[active].classList.remove('found');
  active = (active + step + hits.length)%hits.length;
  const row = hits[active];
  row.classList.add('found');
  if (row.closest('details')) row.closest('details').open = true;
  for (const el of all('details',row)) el.open = true;
  row.scrollIntoView({block:'center',inline:'nearest'});
  count.textContent = (active+1)+'/'+hits.length;
}
function search() {
  const value = input.value;
  clearHits(); input.value = value;
  const q = clean(value);
  if (!q) return;
  reveal();
  hits = index.filter(pair=>pair[1].includes(q)).map(pair=>pair[0]);
  if (hits.length) go(1); else count.textContent = '无匹配';
}
input.oninput = e => {if (!e.isComposing) search();};
input.oncompositionend = search;
input.onkeydown = e => {if (e.key==='Enter') go(e.shiftKey ? -1 : 1); if (e.key==='Escape') clearHits();};
one('#next').onclick = () => go(1);
one('#prev').onclick = () => go(-1);
one('#reset').onclick = () => { clearHits(); reveal(); input.focus(); };
for (const btn of all('.zoom')) btn.onclick = () => {
  const img = one('img',btn);
  one('#big').src = img.src; one('#big').alt = img.alt;
  one('#picture-title').textContent = one('figcaption',btn.closest('figure')).textContent;
  dialog.showModal();
};
one('#close').onclick = () => dialog.close();
dialog.onclick = e => {if (e.target===dialog) dialog.close();};
function updateNav() {
  const current = all('section').filter(s=>s.getBoundingClientRect().top<=165).pop() || one('section');
  for (const a of buttons) a.classList.toggle('active',a.hash==='#'+current.id);
}
window.addEventListener('scroll',updateNav,{passive:true}); updateNav();
let folded = [];
window.addEventListener('beforeprint',()=>{
  folded = all('details:not([open])');
  for (const el of folded) el.open = true;
  for (const img of all('figure img')) img.loading = 'eager';
});
window.addEventListener('afterprint',()=>{for (const el of folded) el.open=false;});
})();
