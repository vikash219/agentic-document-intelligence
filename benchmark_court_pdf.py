"""Public-source PDF ingestion smoke audit; concordance, not gold accuracy."""
from pathlib import Path
import argparse, hashlib, json, re, subprocess, difflib
from collections import Counter
import fitz
from document_intelligence import ingest

SOURCES={
 "order-njd.pdf":{
   "url":"https://www.govinfo.gov/content/pkg/USCOURTS-njd-2_14-cv-06997/pdf/USCOURTS-njd-2_14-cv-06997-2.pdf",
   "page_1_anchors":["DISTRICT OF NEW JERSEY","Civil Action No. 14-6997","OPINION & ORDER","ECF No. 183"]},
 "order-dcd.pdf":{
   "url":"https://www.govinfo.gov/content/pkg/USCOURTS-dcd-1_02-cv-02271/pdf/USCOURTS-dcd-1_02-cv-02271-1.pdf",
   "page_1_anchors":["FOR THE DISTRICT OF COLUMBIA","Civil Action No. 02-2271","MEMORANDUM OPINION AND ORDER","Rule 11"]}
}
def normalized(text):
    return re.findall(r"\w+",text.casefold())
def token_f1(a,b):
    common=sum((Counter(a)&Counter(b)).values())
    return (2*common/(len(a)+len(b))) if a or b else 1.0
def audit_pdf(path,name):
    spans,warnings=ingest(path)
    with fitz.open(path) as doc: count=len(doc)
    pdf_results=[]
    for i in range(1,count+1):
        candidate=" ".join(s.text for s in spans if s.page==i)
        baseline=subprocess.run(["pdftotext","-f",str(i),"-l",str(i),str(path),"-"],capture_output=True,check=True).stdout.decode("utf-8")
        a,b=normalized(candidate),normalized(baseline)
        pdf_results.append({"page":i,"pipeline_tokens":len(a),"poppler_tokens":len(b),"token_multiset_f1":token_f1(a,b),
                            "sequence_similarity":difflib.SequenceMatcher(None,a,b,autojunk=False).ratio()})
    anchors=[]; first=" ".join(normalized(" ".join(s.text for s in spans if s.page==1)))
    for anchor in SOURCES[name]["page_1_anchors"]:
        anchors.append({"anchor":anchor,"found":(" ".join(normalized(anchor)) in first)})
    return {"name":name,"url":SOURCES[name]["url"],"sha256":hashlib.sha256(path.read_bytes()).hexdigest(),"pages":count,
            "warnings":warnings,"anchors":anchors,"per_page":pdf_results}

def main():
    p=argparse.ArgumentParser(); p.add_argument("directory",type=Path); p.add_argument("--output",default=Path("court_pdf_report.json"),type=Path);a=p.parse_args()
    results=[audit_pdf(a.directory/name,name) for name in SOURCES]
    pages=[page for r in results for page in r["per_page"]]
    anchors=[anchor for r in results for anchor in r["anchors"]]
    report={"scope":"Two public court PDFs; manually selected first-page anchor check; independent Poppler extraction concordance, not ground-truth accuracy",
            "documents":len(results),"pages":len(pages),"anchors_found":sum(x["found"] for x in anchors),"anchors_total":len(anchors),
            "mean_page_multiset_f1":sum(p["token_multiset_f1"] for p in pages)/len(pages),
            "mean_page_sequence_similarity":sum(p["sequence_similarity"] for p in pages)/len(pages),
            "documents_detail":results}
    a.output.write_text(json.dumps(report,indent=2));print(json.dumps({k:v for k,v in report.items() if k!="documents_detail"},indent=2))
if __name__=="__main__": main()
