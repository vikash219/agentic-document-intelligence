"""Independent evidence-first document intelligence. Python 3.10+."""
from __future__ import annotations
from dataclasses import dataclass, asdict
from html.parser import HTMLParser
from pathlib import Path
from collections import Counter
import argparse, hashlib, json, re
import fitz

@dataclass(frozen=True)
class Span:
    id: str
    text: str
    page: int | None = None
    bbox: tuple | None = None

def normalize(text):
    return " ".join(text.split())

class Blocks(HTMLParser):
    """Extract visible text blocks; discard navigation, scripts and styling."""
    block_tags = {"h1","h2","h3","h4","p","li","td","th","blockquote"}
    excluded = {"nav","script","style","footer","header","noscript"}
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.skip=[]; self.active=None; self.buffer=[]; self.rows=[]
    def handle_starttag(self, tag, attrs):
        if self.skip:
            if tag in self.excluded: self.skip.append(tag)
            return
        if tag in self.excluded: self.skip.append(tag); return
        if (tag in self.block_tags or (tag=="div" and "data-id" in dict(attrs))) and not self.active:
            self.active=tag; self.buffer=[]
        if tag=="br" and self.active: self.buffer.append(" ")
    def handle_data(self,data):
        if self.active and not self.skip: self.buffer.append(data)
    def handle_endtag(self,tag):
        if self.skip:
            if tag==self.skip[-1]: self.skip.pop()
            return
        if tag==self.active:
            text=normalize("".join(self.buffer))
            if text: self.rows.append(text)
            self.active=None

def ingest(path):
    path=Path(path)
    if not path.is_file(): raise ValueError("Input must be a file")
    if path.stat().st_size>20_000_000: raise ValueError("20 MB input limit")
    ext=path.suffix.lower(); spans=[]; warnings=[]
    if ext in {".html",".htm"}:
        parser=Blocks(); parser.feed(path.read_text(encoding="utf8")); parser.close()
        spans=[Span(f"h{i}",t) for i,t in enumerate(parser.rows,1)]
    elif ext==".pdf":
        with fitz.open(path) as doc:
            if doc.needs_pass: raise ValueError("Encrypted PDF not supported")
            if len(doc)>100: raise ValueError("100 page limit")
            for i,page in enumerate(doc,1):
                blocks=page.get_text("blocks",sort=True)
                if not any(b[4].strip() for b in blocks if b[6]==0):
                    warnings.append(f"Page {i}: no text layer; OCR and human review required")
                for j,b in enumerate(blocks,1):
                    text=normalize(b[4])
                    if b[6]==0 and text:
                        spans.append(Span(f"p{i}b{j}",text,i,tuple(round(v,2) for v in b[:4])))
    elif ext==".txt":
        spans=[Span(f"t{i}",normalize(t)) for i,t in enumerate(path.read_text().splitlines(),1) if normalize(t)]
    else: raise ValueError("Supported formats: PDF, HTML, TXT")
    if not spans: warnings.append("No extractable text")
    return spans,warnings

SCHEMAS={
    "invoice":{"invoice_number":r"Invoice\s*(?:No\.?|Number|#)\s*[:#]?\s*([A-Z0-9-]+)",
               "total":r"(?:Amount due|Grand total|Total due)\s*[:]?\s*((?:USD|INR|EUR|\$)\s*[\d,]+\.\d{2})",
               "date":r"Invoice date\s*:\s*(\d{4}-\d{2}-\d{2})"},
    "agreement":{"effective_date":r"Effective date\s*:\s*(\d{4}-\d{2}-\d{2})",
                 "notice_period":r"Notice period\s*:\s*(\d+\s+days)",
                 "governing_law":r"Governing law\s*:\s*([A-Za-z ]+?)(?=\.|$)"},
    "judgment":{"case_name":r"([\w -]+ v\. [\w -]+(?:\s*\(fictional\))?)",
                "case_number":r"(?:Case|Example)\s+No\.\s*([A-Z0-9-]+)",
                "disposition":r"((?:The application|The appeal|The claim) is (?:dismissed|allowed|granted)\.?)"}
}

def classify(spans):
    joined=" ".join(s.text.lower() for s in spans)
    cues={"invoice":["invoice","total due","amount due","grand total"],"agreement":["agreement","effective date","notice period"],"judgment":[" v. ","disposition","court"]}
    scores={k:sum(c in joined for c in v) for k,v in cues.items()}
    ranked=sorted(scores,key=lambda k:(-scores[k],k))
    if scores[ranked[0]]<2 or scores[ranked[0]]==scores[ranked[1]]: return "unknown",scores
    return ranked[0],scores

def propose(spans,kind):
    out={}
    for field,pattern in SCHEMAS.get(kind,{}).items():
        found=[]
        for s in spans:
            for match in re.finditer(pattern,s.text,re.I):
                found.append({"value":match[1].strip(),"span_id":s.id,"quote":match[0],"page":s.page})
        values={normalize(x["value"]).casefold() for x in found}
        out[field]={"candidates":found,"status":"missing" if not found else "ambiguous" if len(values)>1 else "proposed"}
    return out

def verify(spans,proposals):
    byid={s.id:s for s in spans}; review=[]; fields={}
    for field,entry in proposals.items():
        candidates=entry["candidates"]
        supported=[c for c in candidates if c["span_id"] in byid and c["quote"] in byid[c["span_id"]].text and c["value"] in c["quote"]]
        values={normalize(c["value"]).casefold() for c in supported}
        if len(values)==1 and len(supported)==len(candidates) and entry["status"]=="proposed":
            fields[field]={"status":"verified","value":supported[0]["value"],"evidence":supported}
        else:
            reason="missing" if not candidates else "conflicting or unsupported evidence"
            review.append({"field":field,"reason":reason,"candidates":candidates})
            fields[field]={"status":"review","value":None,"evidence":supported}
    return fields,review

def run(path):
    spans,warnings=ingest(path); kind,scores=classify(spans)
    proposed=propose(spans,kind); fields,review=verify(spans,proposed)
    if kind=="unknown": review.append({"field":"document_type","reason":"insufficient or conflicting classification cues"})
    review.extend({"field":"ingestion","reason":w} for w in warnings)
    # Safety gate: never accept unresolved document as fully verified.
    return {"source":Path(path).name,"sha256":hashlib.sha256(Path(path).read_bytes()).hexdigest(),
            "document_type":kind,"classification_scores":scores,
            "status":"REVIEW" if review else "VERIFIED",
            "spans":[asdict(s) for s in spans],"fields":fields,"review_queue":review,
            "trace":[{"stage":"ingest","spans":len(spans)},{"stage":"classify","result":kind},
                     {"stage":"extract","fields":len(proposed)},{"stage":"verify","verified":sum(x["status"]=="verified" for x in fields.values())},
                     {"stage":"route","review_items":len(review)}]}

def main():
    p=argparse.ArgumentParser(); p.add_argument("file",nargs="+"); p.add_argument("--output",type=Path)
    args=p.parse_args(); reports=[run(f) for f in args.file]; payload=json.dumps(reports,indent=2)
    if args.output: args.output.write_text(payload)
    else: print(payload)

if __name__=="__main__": main()
