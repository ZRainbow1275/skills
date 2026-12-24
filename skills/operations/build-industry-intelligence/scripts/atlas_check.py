"""Exercise the built HTML offline. Requires Playwright Python and Chromium."""
import argparse
import json
import os
from pathlib import Path
import sys
from xml.etree import ElementTree

WIDTHS = (1440, 1024, 768, 390, 320)
PROBE = """() => {
 const d=JSON.parse(document.getElementById('dataset').textContent);
 const one=(s,el=document)=>el.querySelector(s), all=(s,el=document)=>Array.from(el.querySelectorAll(s));
 const verify=(ok,msg)=>{if(!ok)throw Error(msg)};
 const go=i=>one('nav [data-ch="'+i+'"]').click();
 let views=0,matrices=0;
 for(const [i,c] of d.chapters.entries()){
  go(i);
  const ch=one('#ch'+i);
  verify(ch&&!ch.hidden&&all('.fact',ch).length===3,c.key+' / metrics');
  for(const t of c.tiles){
   const el=document.getElementById(t.id);
   verify(el&&ch.contains(el),t.id+' / tile');
   for(const [j,v] of (t.views||[{}]).entries()){
    if(t.views)one('.choices [data-switch="'+j+'"]',el).click();
    const o={...t,...v};
    verify(one('.head h2',el).textContent===o.title&&one('.note',el).textContent===o.note,t.id+' / stale title or note');
    verify(one('.read',el).textContent===(o.take||''),t.id+' / stale conclusion');
    verify(!all('svg',el).some(x=>/="[^"]*(?:NaN|Infinity)[^"]*"/.test(x.outerHTML)),t.id+' / invalid coordinates');
    if(t.kind==='matrix'){
     const last=all('.heat',el).at(-1);last.click();matrices++;
     verify(one('.drill',el).textContent.includes(last.textContent),t.id+' / drill');
    }
    if(one('.artbtn',el)){
     views++;one('.gridbtn',el).click();
     verify(all('dialog table tbody tr').length===o.rows.length,t.id+' / table size');
     verify(one('#label').textContent===o.title,t.id+' / table title');
     one('#x').click();
    }
   }
   if(t.views)one('.choices [data-switch="0"]',el).click()
  }
 }
 go(0);
 verify(one('.heroimage img')?.naturalWidth>0||one('.leadplot')?.textContent.length,'cover');
 one('.rawtop').click();
 const modes=all('dialog .snav [data-shelf]').map(b=>b.dataset.shelf);
 for(const i of modes){
  one('dialog .snav [data-shelf="'+i+'"]').click();
  verify(one('dialog [data-shelf-results]').textContent.length,'empty shelf '+i);
 }
 one('dialog .snav [data-shelf="0"]').click();one('dialog .mini').click();
 verify(one('dialog a[download]')&&one('#zoom img'),'original viewer');
 one('#zoom').click();one('#x').click();one('#lib').click();
 verify(one('dialog .pager'),'reading index');one('#x').click();
 return {chapters:d.chapters.length,charts:views,heatmaps:matrices,shelf:modes.length,readings:d.reads.length}
}"""

def check(path):
    from playwright.sync_api import sync_playwright
    failures = []
    exe = os.getenv('CHROMIUM') or ('/tmp/chromium' if os.access('/tmp/chromium',os.X_OK) else None)
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=exe)
        ctx = browser.new_context(offline=True,viewport={'width':1440,'height':960},reduced_motion='reduce')
        page = ctx.new_page()
        page.set_default_timeout(12000)
        page.on('pageerror',lambda e: failures.append(str(e)))
        page.on('request',lambda req: failures.append('unexpected external request') if req.url.startswith(('http:','https:')) else None)
        page.goto(path.resolve().as_uri(),wait_until='load')
        page.evaluate('() => document.fonts.ready.then(()=>true)')
        results = page.evaluate(PROBE)
        with page.expect_download() as grab:
            page.locator('#ch0 .artbtn').first.click()
        if not ElementTree.parse(grab.value.path()).getroot().tag.endswith('svg'):
            failures.append('invalid SVG')
        page.locator('#mode').click()
        for w in WIDTHS:
            page.set_viewport_size({'width':w,'height':900})
            page.evaluate('() => new Promise(done => requestAnimationFrame(()=>requestAnimationFrame(()=>done(true))))')
            overflow=page.evaluate("""() => ['html','header','.tile','.facts','.fact','.chart:not(.leadplot)','.hero','.foot'].flatMap(s=>Array.from(document.querySelectorAll(s)).filter(e=>!e.closest('.snapshot')&&e.clientWidth&&e.scrollWidth>e.clientWidth+3).map(e=>s+' '+(e.closest('[id]')?.id||'')))""")
            if overflow:failures.append(str(w)+'px overflow '+str(overflow[:5]))
        page.evaluate("document.getElementById('mode').click()")
        page.locator('#menu').click()
        page.locator('nav [data-ch="7"]').click()
        if not page.locator('#ch7').is_visible():failures.append('mobile chapter switch')
        browser.close()
    if failures:raise ValueError(' / '.join(failures[:8]))
    return {**results,'widths':WIDTHS,'offline':True}

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('html',type=Path)
    try:
        print(json.dumps(check(parser.parse_args().html),ensure_ascii=False))
    except Exception as exc:
        sys.exit('atlas_check: '+str(exc))
