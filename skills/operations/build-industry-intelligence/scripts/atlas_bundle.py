"""Package a signed-off single-file atlas and only the requested HTML originals."""
import argparse
import base64
import csv
import hashlib
import io
import json
import os
import re
import sys
import zipfile
from html import escape
from pathlib import Path

MARKER = '<meta name="atlas-release" content="verified">'
DATA = '<script type="application/json" id="dataset">'
GRAPHS = set('bars part chart change bridge matrix cloud'.split())
EXT = {'jpeg': 'jpg', 'png': 'png', 'webp': 'webp'}
PRIVATE = re.compile(
    r'(?i)/workspace/scratch/|/home/agent/|/mnt/data/|file:///|\.sites-checkout/'
    r'|(?:[?&]|&amp;|\\u0026)(?:u_atoken|u_asig|auth|signature|token|secret|key|cookie|password|'
    r'access_token|api_key|x-amz-signature|x-goog-signature|sig)=(?!=)'
)


def read_page(path):
    if path.suffix.lower() not in ('.html', '.htm'):
        raise ValueError('仅接收 HTML 原件')
    raw = path.read_bytes()
    html = raw.decode('utf-8')
    if not re.search(r'(?i)<html\b', html) or PRIVATE.search(html):
        raise ValueError('请检查 HTML 格式、工作区路径和私有链接')
    return raw, html


def unpack(html):
    head, _, body = html.partition('</head>')
    if head.count(MARKER) != 1 or '<head>' not in head or body.count(DATA) != 1:
        raise ValueError('请使用 atlas.py 已签发的单文件')
    before, css = head.split('<style>', 1)
    css, after = css.split('</style>', 1)
    start, data = body.split(DATA, 1)
    data, code = data.split('</script>', 1)
    middle, code = code.split('<script>', 1)
    js, end = code.split('</script>', 1)
    d = json.loads(data)
    if (d.get('schema') != 'industry.atlas/1' or not d.get('chapters') or
            not d.get('reads') or not d.get('sources') or not d.get('images') or
            '校对稿' in d.get('title', '') or '未签发' in d.get('editionLabel', '') or
            '校对' in d.get('editionLabel', '') or d.get('proof')):
        raise ValueError('请检查正式数据和校对标记')
    shell = (before + '<style>%%CSS%%</style>' + after + '</head>' + start + DATA
             + '%%DATA%%</script>' + middle + '<script>%%JS%%</script>' + end)
    shell = shell.replace(MARKER, '<meta name="atlas-release" content="proof">')
    shell = re.sub(r'<title>.*?</title>', '<title>%%TITLE%%</title>', shell, count=1, flags=re.S)
    return d, css, js, shell


def safe(value):
    if isinstance(value, str) and re.match(r'^[\s\x00-\x1f\ufeff]*[=+@\-＝＋＠－]', value):
        return "'" + value
    return value


def table(rows):
    buf = io.StringIO(newline='')
    csv.writer(buf).writerows([safe(v) for v in row] for row in rows)
    return buf.getvalue().encode('utf-8-sig')


def sheet(v, d):
    """Use the visible view's data, preserving zeros, missing values and source IDs."""
    k = v['kind']
    if k == 'scenario':
        keys = 'knob min max step rate start periods base unit formula'.split()
        return table([['变量','下限','上限','步长','默认值','起点','期数','基准','单位','公式'],
                      [v.get(key) for key in keys]])
    headers = {
        'bars': ['项目','数值','展示值'], 'part': ['组别', *v.get('labels', [])],
        'chart': ['期间', *v.get('labels', [])], 'cloud': ['对象', *v.get('labels', [])],
        'change': ['对象', *v.get('labels', []),'变化'], 'bridge': ['项目','变动或总量','行类型'],
        'explore': v.get('cols'), 'matrix': ['行','列','数值','展示值','说明','下钻'],
        'replay': ['操作','页面读数','状态','说明'], 'gallery': ['图号','标题','说明'],
    }
    rows = [headers.get(k, ['节点','结论','事实或条件']) + ['来源编号','原件链接']]
    def add(values, ref):
        refs = [ref] if ref else v['refs']
        rows.append(values + [' | '.join(refs), ' | '.join(d['sources'][s]['url'] for s in refs)])
    for i, r in enumerate(v['rows']):
        ref = v['rowRefs'][i] if v.get('rowRefs') else None
        if k == 'matrix':
            for j, x in enumerate(r[1:]):
                def cell(name):
                    return v[name][i][j] if v.get(name) else None
                add([r[0], v['cols'][j+1], x, cell('display'), cell('details'), cell('paths')],
                    cell('cells') or ref)
            continue
        if k in ('bars','cloud') and len(r) > 3:
            ref = r[3] or ref
        if k == 'bars':
            r = [r[0], r[1], r[2] if len(r) > 2 else r[1]]
        elif k == 'cloud':
            r = r[:3]
        elif k == 'part':
            r = [r[0], *r[1]]
        elif k == 'bridge':
            r = [r[0], r[1], '总量' if len(r) > 2 and r[2] else '变动']
        elif k == 'change' and len(r) == 3:
            r = [*r, None]
        elif k == 'gallery':
            ref = d['images'][r[0]]['ref']
        add(r, ref)
    return table(rows)


def views(d):
    for i, chapter in enumerate(d['chapters'], 1):
        for j, tile in enumerate(chapter['tiles'], 1):
            for n, override in enumerate(tile.get('views') or [{}], 1):
                yield f'{i:02}-{j:02}-{n:02}', chapter['label'], tile | override


# Use the renderer's own download handlers. Never recalculate the charts here.
CAPTURE = """graphs => {
 const results = [], blobs = [];
 const create = URL.createObjectURL, click = HTMLAnchorElement.prototype.click;
 try {
   URL.createObjectURL = blob => {
     if (blob.type.startsWith('image/svg+xml')) blobs.push(blob.text());
     return create.call(URL, blob);
   };
   HTMLAnchorElement.prototype.click = function(){};
   for (const [i, ch] of JSON.parse(document.getElementById('dataset').textContent).chapters.entries()) {
     document.querySelector('nav [data-ch="'+i+'"]').click();
     for (const t of ch.tiles) {
       const el = document.getElementById(t.id);
       for (const [k, view] of (t.views || [{}]).entries()) {
         if (!graphs.includes(view.kind || t.kind)) continue;
         if (t.views) el.querySelector('.choices [data-switch="'+k+'"]').click();
         el.querySelector('.artbtn').click();
         if (blobs.length !== results.length + 1) throw Error('SVG · '+t.id);
         results.push(blobs.at(-1));
       }
     }
   }
 } finally {URL.createObjectURL = create; HTMLAnchorElement.prototype.click = click}
 return Promise.all(results);
}"""
RASTER = """async svg => {
 const image = new Image();
 image.src = URL.createObjectURL(new Blob([svg], {type:'image/svg+xml'}));
 try {
   await image.decode();
   const canvas = document.createElement('canvas');
   canvas.width = 2480;
   canvas.height = Math.round(canvas.width * image.height / image.width);
   const ctx = canvas.getContext('2d');
   if (!ctx) return null;
   ctx.drawImage(image, 0, 0, canvas.width, canvas.height);
   return canvas.toDataURL('image/png').split(',')[1];
 } catch {return null} finally {URL.revokeObjectURL(image.src)}
}"""


def figures(html, ids, files):
    try:
        from playwright.sync_api import sync_playwright, Error
    except ImportError as exc:
        raise ValueError('导图需要 Python Playwright 和 Chromium') from exc
    exe = os.environ.get('CHROMIUM') or ('/tmp/chromium' if os.access('/tmp/chromium', os.X_OK) else None)
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=exe, args=['--disable-dev-shm-usage'])
            context = browser.new_context(offline=True, viewport={'width':1480, 'height':1000})
            page = context.new_page()
            page.set_content(html)
            page.evaluate('() => document.fonts.ready.then(() => true)')
            svgs = page.evaluate(CAPTURE, sorted(GRAPHS))
            page.close()
            raster = context.new_page()
            for no, svg in zip(ids, svgs, strict=True):
                if not svg.startswith('<svg') or PRIVATE.search(svg):
                    raise ValueError('图表导出异常 ' + no)
                files[f'figures/svg/{no}.svg'] = svg
                png = raster.evaluate(RASTER, svg)
                if png:
                    files[f'figures/png/{no}.png'] = base64.b64decode(png, validate=True)
            browser.close()
    except Error as exc:
        raise ValueError('导图失败，请检查 Chromium 和网页导图按钮') from exc


REBUILD = r'''"""Rebuild an offline editing proof with Python 3.10+."""
import base64, json, re
from html import escape
from pathlib import Path

here = Path(__file__).resolve().parent
def read(name):
    return (here / name).read_text(encoding='utf-8')
d = json.loads(read('issue.json'))
for image in d['images'].values():
    name = image['src']
    if not re.fullmatch(r'images/[0-9]+\.(?:png|jpg|webp)', name):
        raise ValueError('请使用 images 目录中的编号原图')
    path = (here.parent / name).resolve()
    if path.parent != here.parent / 'images':
        raise ValueError('图片路径超出目录')
    fmt = 'jpeg' if path.suffix == '.jpg' else path.suffix[1:]
    image['src'] = 'data:image/' + fmt + ';base64,' + base64.b64encode(path.read_bytes()).decode()
d['editionLabel'] = '排版校对 · 未签发'
d['title'] = '校对稿 · ' + d['title']
data = json.dumps(d, ensure_ascii=False, allow_nan=False, separators=(',', ':'))
parts = {'CSS': read('atlas.css'), 'JS': read('atlas.js'),
         'TITLE': escape(d['title'] + ' · ' + d['issue']),
         'DATA': data.replace('<', r'\u003c').replace('>', r'\u003e').replace('&', r'\u0026')}
html = re.sub(r'%%(CSS|JS|TITLE|DATA)%%', lambda m: parts[m[1]], read('template.html'))
with (here.parent / 'proof.html').open('x', encoding='utf-8') as out:
    out.write(html)
'''

README = """# 阅读与复用

解压后打开 index.html，按栏目找图、切换口径的底表和原件。site/index.html 是本期签发时的单文件，可单独复制。原件网址须联网打开。

在 tables/views.csv 查阅图号、标题和口径。三段编号依次对应栏目、组件和视图。
热图每格一行，空数值表示缺失。编号可联查 tables/sources.csv 与 tables/reads.csv。
CSV 为 UTF-8，可能被表格软件当作公式的文本前有单引号，原值以 JSON 为准。
images 保存嵌入原图，出处与署名见 tables/images.csv。manifest.json 记录各文件字节数和 SHA-256。

修改 editable/issue.json、atlas.css、atlas.js 或对应编号原图后，在解压目录运行
`python3 editable/rebuild.py`。使用 Python 3.10 或更新版本。脚本生成独立校对稿 proof.html。
再次重建前请另存已有校对稿。图表文件和 CSV 保持签发时的版本。正式改版需重新核验和签发。
"""


def package(source, out, originals=(), render=False):
    if out.suffix.lower() != '.zip' or out.exists():
        raise ValueError('请指定新的 .zip 文件名')
    raw, html = read_page(source)
    d, css, js, shell = unpack(html)
    files = {'site/index.html': raw, 'editable/atlas.css': css, 'editable/atlas.js': js,
             'editable/template.html': shell, 'editable/rebuild.py': REBUILD, 'README.md': README}
    def link(path, text):
        return f'<a href="{escape(path)}">{escape(text)}</a> '
    heading = escape(d['title'] + ' · ' + d['issue'])
    index = ['''<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>*{box-sizing:border-box}html{background:#f2f5f6}
body{max-width:1280px;margin:auto;padding:3vw;color:#10344d;font:15px/1.62 system-ui;display:flex;flex-wrap:wrap;gap:12px;align-items:stretch}
h1,h2{flex-basis:100%;margin:0;letter-spacing:-.02em}h1{padding:32px;background:linear-gradient(110deg,#0c3042,#11695f);color:white;border-radius:18px}
a{color:#00695e;text-decoration:none;font-weight:600}a:hover{text-decoration:underline}
body>a,section a:not(:first-of-type){display:inline-block;background:#e2eeed;border-radius:8px;padding:7px 12px;margin-right:5px;font-size:13px}
h2{font-size:20px;margin:18px 0 3px}section{background:white;border:1px solid #dbe5e8;padding:18px;border-radius:13px;flex:0 0 calc((100% - 24px)/3);overflow-wrap:anywhere}
small{color:#547483;letter-spacing:.055em}section a:first-of-type{display:block;font-weight:700;font-size:16px;color:#10344d;margin:6px 0 12px}
img{display:block;background:#f3f6f8;width:100%;height:228px;object-fit:contain;margin-top:14px}
@media(max-width:920px){section{flex-basis:calc(50% - 6px)}}@media(max-width:620px){section{flex-basis:100%}h1{font-size:23px;padding:22px}}</style>''',
             f'<title>{heading}</title><body><h1>{heading}</h1>', link('site/index.html','阅读本期'),
             link('README.md','改稿说明'), link('editable/issue.json','编辑数据')]
    for i, path in enumerate(originals, 1):
        name = f'originals/{i:02}.html'
        files[name] = read_page(path)[0]
        index.append(link(name, f'历史原稿 {i}'))
    for key, label in [('reads','逐篇阅读'),('sources','来源'),('images','原图出处'),('views','图表目录')]:
        index.append(link(f'tables/{key}.csv', label))
    files['tables/reads.csv'] = table([['首发日','渠道','主题','题名','阅读发现','原件链接','核读编号'], *d['reads']])
    if d.get('locators'):
        files['tables/locators.csv'] = table([['核读编号','定位短语','正文字符数','字符偏移（从零开始）'],
            *[[key,*loc] for key,loc in d['locators'].items()]])
        index.append(link('tables/locators.csv','原文定位'))
    if d.get('editions'):
        files['tables/pages.csv'] = table([['来源编号','题名','发布日期','页序','页面链接','报告入口'],
            *[[x['ref'],x['title'],x['date'],i,u,x['url']] for x in d['editions'] for i,u in enumerate(x['pages'],1)]])
        index.append(link('tables/pages.csv','逐页链接'))
    for i,tab in enumerate(d.get('tables',[]),1):
        name=f'tables/originals/{i:03}.csv'
        url=d['sources'][tab['ref']]['url']
        files[name]=table([tab['cols']+['原表出处'],*[row+[url] for row in tab['rows']]])
        index.append(link(name,tab['title']))
    fields = 'short title date url note upstream ledger_id'.split()
    files['tables/sources.csv'] = table([['来源编号','简称','题名','日期','原件链接','说明','上游','主账编号'],
                                        *[[k, *(s.get(f) for f in fields)] for k,s in d['sources'].items()]])
    photos = [['图号','原图','说明','署名','来源编号','原件链接']]
    for i, (key, item) in enumerate(d['images'].items(), 1):
        meta, body = item['src'].split(',', 1)
        fmt = re.fullmatch('data:image/(jpeg|png|webp);base64', meta)
        if not fmt:
            raise ValueError('原图格式错误')
        name = f'images/{i:04}.{EXT[fmt[1]]}'
        files[name] = base64.b64decode(body, validate=True)
        item['src'] = name
        photos.append([key,name,item['alt'],item['credit'],item['ref'],d['sources'][item['ref']]['url']])
    files['tables/images.csv'] = table(photos)
    files['editable/issue.json'] = json.dumps(d, ensure_ascii=False, indent=2, allow_nan=False)
    charts = [no for no, _, v in views(d) if v['kind'] in GRAPHS]
    if render:
        figures(html, charts, files)
    catalog = [['编号','栏目','组件','类型','标题','切换项','口径','来源编号','底表','SVG','PNG']]
    last = None
    for no, chapter, v in views(d):
        name = f'tables/views/{no}.csv'
        files[name] = sheet(v, d)
        svg, png = [f'figures/{fmt}/{no}.{fmt}' for fmt in ('svg','png')]
        tab = v.get('tab', '')
        catalog.append([no,chapter,v['id'],v['kind'],v['title'],tab,v['note'],' | '.join(v['refs']),
                        name,svg if svg in files else '',png if png in files else ''])
        if chapter != last:
            index.append('<h2>' + escape(chapter) + '</h2>')
            last = chapter
        index.append(f'<section><small>{no}　{escape(tab)}</small><br>' +
                     link('site/index.html#'+v['id'], v['title']) + link(name, '底表'))
        if svg in files:
            index.append(link(svg, 'SVG') + (link(png, 'PNG') if png in files else '') +
                         f'<img loading="lazy" src="{svg}" alt="{escape(v["title"])}">')
        index.append('</section>')
    index.append('<h2>原图</h2>')
    for key, name, alt, credit, *_ in photos[1:]:
        index.append(f'<section>{link(name, alt)}{escape(credit)}<img loading="lazy" src="{name}" alt="{escape(alt)}"></section>')
    files['index.html'] = '\n'.join(index) + '</body></html>'
    counts = dict(reads=len(d['reads']), sources=len(d['sources']), images=len(d['images']),
                  originals=len(originals), views=len(catalog)-1, charts=len(charts),
                  svg=sum(k.endswith('.svg') for k in files), png=sum(k.startswith('figures/png/') for k in files))
    files['tables/views.csv'] = table(catalog)
    manifest = dict(title=d['title'], issue=d['issue'], counts=counts, files={})
    with out.open('xb') as target:
        try:
            with zipfile.ZipFile(target, 'w', compression=zipfile.ZIP_DEFLATED) as z:
                for name, data in files.items():
                    if isinstance(data, str):
                        data = data.encode()
                    z.writestr(name, data)
                    manifest['files'][name] = dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
                z.writestr('manifest.json', json.dumps(manifest, ensure_ascii=False, indent=2))
        except Exception:
            target.close()
            out.unlink(missing_ok=True)
            raise
    return counts


def main():
    parser = argparse.ArgumentParser(description='根据已签发的离线周报生成网站与资料包')
    parser.add_argument('input', type=Path)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--original', type=Path, action='append', default=[], help='另附历史 HTML，可重复')
    parser.add_argument('--figures', action='store_true', help='批量导出 SVG 及浏览器支持的 2480 像素 PNG')
    args = parser.parse_args()
    try:
        print(json.dumps(package(args.input, args.out, args.original, args.figures)))
    except (ValueError, KeyError, OSError, TypeError, AttributeError, IndexError) as exc:
        sys.exit('atlas_bundle: ' + str(exc))


if __name__ == '__main__':
    main()
