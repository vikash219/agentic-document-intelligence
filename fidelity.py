"""Independent demonstration: HTML / born-digital PDF -> canonical judgment."""
from html.parser import HTMLParser
from html import escape
from pathlib import Path
import json, re, hashlib
import fitz

def norm(s):
    return ' '.join(s.split())

class LegalHTML(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.records=[]; self.active=None; self.tag=None; self.parts=[]
    def handle_starttag(self, tag, attrs):
        did=dict(attrs).get('data-id')
        if did:
            if self.active: raise ValueError('Nested record')
            self.tag=tag; self.active=did; self.parts=[]
    def handle_data(self, data):
        if self.active: self.parts.append(data)
    def handle_endtag(self, tag):
        if self.active and tag==self.tag:
            self.records.append({'id':self.active,'text':norm(''.join(self.parts))})
            self.active=None

def html_records(path):
    p=LegalHTML(); p.feed(Path(path).read_text()); return p.records

def pdf_records(path):
    # Adapter for this single-column document family; unknown layouts go to review.
    records=[]
    headings = {'Background':'heading-1','Reasons':'heading-2','Disposition':'heading-3'}
    with fitz.open(path) as doc:
        for i,page in enumerate(doc,1):
            for line in page.get_text(sort=True).splitlines():
                line=line.strip()
                if not line or line.startswith('SYNTHETIC TRAINING EXAMPLE') or line.startswith('Page '): continue
                match=re.match(r'^\[(\d+)\]\s',line)
                note=re.match(r'^\[(fn\d+)\]\s',line)
                if not records: rid='title'
                elif len(records)==1: rid='court'
                elif line in headings: rid=headings[line]
                elif match: rid='p'+match[1]
                elif note: rid=note[1]
                else:
                    records[-1]['text']+=' '+line
                    continue
                records.append({'id':rid,'text':line,'page':i})
    return [{**r,'text':norm(r['text'])} for r in records]

def audit(expected, actual):
    ids=[r['id'] for r in actual]; exp=[r['id'] for r in expected]
    errors=[]
    if ids!=exp: errors.append('Record order/coverage mismatch')
    if len(ids)!=len(set(ids)): errors.append('Duplicate record IDs')
    by_id={r['id']:r['text'] for r in actual}
    for r in expected:
        if by_id.get(r['id'])!=r['text']: errors.append('Missing or altered: '+r['id'])
    for r in actual:
        if not r['id'].startswith('fn'):
            for ref in re.findall(r'\[(fn\d+)\]',r['text']):
                if ref not in ids: errors.append('Unresolved footnote: '+ref)
    return {'status':'REVIEW' if errors else 'PASS','expected_records':len(exp),
            'actual_records':len(ids),'issues':errors}

def render(records):
    out=['<!doctype html><html lang="en"><meta charset="utf-8"><title>Cleaned fictional judgment</title>',
         '<style>body{font:17px/1.75 Georgia,serif;color:#192a39;max-width:760px;margin:48px auto;padding:0 24px}header{font:12px system-ui;letter-spacing:.12em;color:#8b4513;border-bottom:2px solid #b9915c;padding:12px 0}h1{font-size:32px;line-height:1.2}h2{font-size:21px;margin-top:24px}aside{border-top:1px solid #c6cdd2;margin-top:30px;font-size:14px}a{color:#145b76}</style>',
         '<header>SYNTHETIC DEMONSTRATION · NOT A REAL LEGAL DECISION</header><main>']
    for r in records:
        rid=escape(r['id']); s=escape(r['text'])
        if rid=='fn1': out.append('<aside><h2>Footnotes</h2>')
        if not rid.startswith('fn'):
            s=re.sub(r'\[(fn\d+)\]',r'<a href="#\1">[\1]</a>',s)
        t='h1' if rid=='title' else 'h2' if rid.startswith('heading') else 'p'
        out.append(f'<{t} id="{rid}">{s}</{t}>')
    out.append('</aside></main></html>')
    return '\n'.join(out)

if __name__=='__main__':
    h=html_records('source.html'); p=pdf_records('source.pdf')
    ground=json.loads(Path('expected.json').read_text())
    clean=render(h); Path('cleaned.html').write_text(clean)
    # Fault injection: remove a footnote and change a legally significant date.
    corrupt=[dict(r) for r in p if r['id']!='fn2']
    for r in corrupt:
        if r['id']=='p1': r['text']=r['text'].replace('15 March','16 March')
    result={'dataset':'Fictional, controlled single judgment; not production benchmark',
            'html':audit(ground,h),'pdf':audit(ground,p),'fault_injection':audit(ground,corrupt),
            'sources':{f:hashlib.sha256(Path(f).read_bytes()).hexdigest() for f in ['source.html','source.pdf']}}
    Path('audit.json').write_text(json.dumps(result,indent=2))
    assert result['html']['status']==result['pdf']['status']=='PASS'
    assert result['fault_injection']['status']=='REVIEW'
    print(json.dumps(result,indent=2))
