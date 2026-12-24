"""Offline bundle tests. Inputs contain only synthetic data."""
import base64
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
import zipfile

import atlas_bundle as bundle


def example():
    source = dict(title='样本', url='https://example.org/')
    tile = dict(id='plot', kind='matrix', title='测试', note='单位', refs=['a'],
                rows=[['a', 0, None]], cols=['行','甲','乙'], cells=[['a','a']],
                views=[dict(tab='甲'), dict(tab='乙', rows=[['b',-3,1]])])
    d = dict(schema='industry.atlas/1', title='测试', issue='本期', sources={'a':source},
             images={'../img':dict(src='data:image/png;base64,iVBORw0KGgo=',credit='署名',alt='图',ref='a')},
             reads=[['今天','乙','丙',' =123','@x',source['url'],'ID']],
             chapters=[dict(label='试验',tiles=[tile])])
    js = """let sel=0;
document.querySelectorAll('[data-switch]').forEach(b=>b.onclick=()=>sel=b.dataset.switch);
document.querySelector('.artbtn').onclick=()=>URL.createObjectURL(new Blob([
'<svg xmlns="http://www.w3.org/2000/svg" width="100" height="25"><title>'+sel+'</title></svg>'
], {type:'image/svg+xml'}));"""
    return ('<html><head>'+bundle.MARKER+'<title>本期</title><style>body{color:red}</style></head>'
            '<body><nav><button data-ch="0"></button></nav><div id="plot"><div class="choices">'
            '<button data-switch="0"></button><button data-switch="1"></button></div>'
            '<button class="artbtn">下载</button></div>'+bundle.DATA+json.dumps(d, ensure_ascii=False)
            +'</script><script>'+js+'</script></body></html>')


class TestBundle(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.page = self.root/'edition.html'
        self.out = self.root/'bundle.zip'
        self.page.write_text(example(), encoding='utf-8')

    def test_roundtrip(self):
        old = self.root/'old.html'
        old.write_bytes(b'<html>old</html>\r\n')
        (self.root/'receipts.jsonl').write_bytes(b'private')
        bundle.package(self.page, self.out, [old])
        with zipfile.ZipFile(self.out) as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(z.read('site/index.html'), self.page.read_bytes())
            self.assertEqual(z.read('originals/01.html'), old.read_bytes())
            self.assertEqual(z.read('images/0001.png'), base64.b64decode('iVBORw0KGgo='))
            self.assertNotIn('receipts.jsonl', z.namelist())
            manifest = json.loads(z.read('manifest.json'))
            self.assertEqual(set(z.namelist())-{'manifest.json'}, set(manifest['files']))
            for name, entry in manifest['files'].items():
                self.assertEqual(entry['sha256'], hashlib.sha256(z.read(name)).hexdigest())
            def rows(name):
                return list(csv.reader(io.StringIO(z.read('tables/'+name+'.csv').decode('utf-8-sig'))))
            self.assertEqual(rows('reads')[1][3:5], ["' =123","'@x"])
            self.assertEqual(rows('views/01-01-01')[2][2], '')
            self.assertEqual(rows('views/01-01-02')[1][2], '-3')
            z.extractall(self.root)
        data = self.root/'editable/issue.json'
        d = json.loads(data.read_bytes())
        d['title'] = '</script><img src=x>'
        data.write_text(json.dumps(d), encoding='utf-8')
        subprocess.run([sys.executable, str(data.parent/'rebuild.py')], check=True)
        html = (self.root/'proof.html').read_text(encoding='utf-8')
        self.assertNotIn(d['title'], html)
        self.assertNotIn(bundle.MARKER, html)
        self.assertIn('data:image/png;base64,iVBORw0KGgo=', html)
        with self.assertRaises(ValueError):
            bundle.package(self.page, self.out)

    def test_reject(self):
        for html in [example().replace(bundle.MARKER,''), example().replace('测试','校对稿'),
                     example().replace('https://example.org/', 'https://example.org/?token=private'),
                     example().replace('测试','/workspace/scratch/x')]:
            self.page.write_text(html,encoding='utf-8')
            with self.assertRaises(ValueError):
                bundle.package(self.page,self.out)
            self.assertFalse(self.out.exists())

    def test_sheets(self):
        d = {'sources':{'s': {'url':'https://example.org'}}}
        for k, row in [('part',['A',[1,2]]),('bars',['A',0]),('bridge',['A',-1,True]),
                       ('change',['A',1,2]),('chart',['A',None,1]),('cloud',['A',1,2,'s'])]:
            buf = bundle.sheet(dict(kind=k, rows=[row], labels=['甲','乙'],refs=['s']),d)
            header, data = csv.reader(io.StringIO(buf.decode('utf-8-sig')))
            self.assertEqual(len(header),len(data),k)
            self.assertEqual(data[-1],'https://example.org')

    @unittest.skipUnless(os.environ.get('ATLAS_TEST_FIGURES'), 'optional browser export')
    def test_figures(self):
        counts = bundle.package(self.page,self.out,render=True)
        self.assertEqual((counts['svg'], counts['png']), (2,2))
        with zipfile.ZipFile(self.out) as z:
            self.assertIn(b'<title>1</title>', z.read('figures/svg/01-01-02.svg'))
            self.assertEqual(int.from_bytes(z.read('figures/png/01-01-01.png')[16:20], 'big'),2480)
