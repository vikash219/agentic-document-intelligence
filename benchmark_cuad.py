"""Reproducible, fixed-window clause retrieval on the official CUAD test split.
No model training or tuning. Gold spans are used only for scoring.
"""
import argparse, collections, hashlib, json, math, re, zipfile
from pathlib import Path

TOKEN = re.compile(r"\b[\w'-]+\b", re.UNICODE)
STOP = frozenset("a an and are as at be by for from has have if in is it of on or that the their this to was were which with should any parts contract related reviewed lawyer highlight details".split())
def terms(text):
    return [m.group().lower() for m in TOKEN.finditer(text) if m.group().lower() not in STOP]

def windows(text,size=120,stride=60):
    tokens=list(TOKEN.finditer(text))
    rows=[]
    for start in range(0,len(tokens),stride):
        end=min(start+size,len(tokens)); lo=tokens[start].start(); hi=tokens[end-1].end()
        rows.append((lo,hi,collections.Counter(terms(text[lo:hi]))))
        if end==len(tokens): break
    return rows

def rank(query,rows):
    qt=set(terms(query)); df=collections.Counter()
    for _,_,tf in rows: df.update(tf.keys())
    n=len(rows); avg=sum(sum(tf.values()) for _,_,tf in rows)/max(1,n) or 1
    def overlap(row): return len(qt & row[2].keys())/max(1,len(qt))
    def bm25(row):
        tf=row[2]; length=sum(tf.values())
        return sum(math.log(1+(n-df[t]+0.5)/(df[t]+0.5))*tf[t]*2.2/(tf[t]+1.2*(0.25+0.75*length/avg)) for t in qt if tf[t])
    return {name:sorted(range(n),key=lambda i:(-fn(rows[i]),i)) for name,fn in [("overlap",overlap),("bm25",bm25)]}

def coverage(gold,row):
    lo,hi=gold; a,b,_=row
    return max(0,min(hi,b)-max(lo,a))/(hi-lo)

def score(golds,rows,order,k):
    picked=[rows[i] for i in order[:k]]
    covered=[max((coverage(g,r) for r in picked),default=0) for g in golds]
    return {"any_half":int(any(c>=0.5 for c in covered)),"all_half":int(all(c>=0.5 for c in covered)),
            "span_half":sum(c>=0.5 for c in covered),"span_full":sum(c>=1 for c in covered)}

def benchmark(raw):
    data=json.loads(raw)["data"]; totals=collections.Counter(); accum=collections.defaultdict(collections.Counter); per=[]
    for doc in data:
        for p in doc["paragraphs"]:
            context=p["context"]; rows=windows(context)
            for q in p["qas"]:
                totals["queries"]+=1
                if not q["answers"]:
                    totals["unanswerable"]+=1; continue
                totals["positive_queries"]+=1
                gold=[]
                for a in q["answers"]:
                    lo=a["answer_start"]; hi=lo+len(a["text"])
                    if lo>=0 and hi>lo and context[lo:hi]==a["text"]: gold.append((lo,hi))
                    else: totals["invalid_gold_spans"]+=1
                gold=sorted(set(gold))
                if not gold:
                    totals["excluded_no_valid_gold"]+=1; continue
                totals["scored_queries"]+=1; totals["scored_gold_spans"]+=len(gold)
                rankings=rank(q["question"],rows)
                result={"id":q["id"],"gold_count":len(gold)}
                for name,order in rankings.items():
                    result[name]={}
                    for k in (1,3,5,10):
                        s=score(gold,rows,order,k)
                        accum[(name,k)].update(s); result[name][str(k)]=s
                per.append(result)
    m={}
    for (name,k),a in accum.items():
        m.setdefault(name,{})[str(k)]={"query_any_span_half":a["any_half"]/totals["scored_queries"],"query_all_spans_half":a["all_half"]/totals["scored_queries"],"gold_span_half_recall":a["span_half"]/totals["scored_gold_spans"],"gold_span_full_recall":a["span_full"]/totals["scored_gold_spans"],"counts":dict(a)}
    # Independent count reconciliation from query-level output.
    assert len(per)==totals["scored_queries"]
    assert sum(x["gold_count"] for x in per)==totals["scored_gold_spans"]
    for name,ks in m.items():
        for k,stats in ks.items():
            for key,v in stats["counts"].items():
                assert sum(x[name][k][key] for x in per)==v
    return {"dataset":"CUAD v1 official test.json","dataset_url":"https://github.com/The-Atticus-Project/cuad/blob/main/data.zip","data_license":"CC BY 4.0 (The Atticus Project)","test_json_sha256":hashlib.sha256(raw).hexdigest(),"documents":len(data),"totals":dict(totals),"protocol":{"window_tokens":120,"stride_tokens":60,"k":[1,3,5,10],"answerable_only":True,"gold_spans_exact_offset_check":True,"no_model_training_or_tuning":True,"half_coverage":"at least 50% of annotated span characters in one retrieved window","full_coverage":"100% of annotated span within one retrieved window"},"metrics":m,"per_query":per}

if __name__=="__main__":
    p=argparse.ArgumentParser(); p.add_argument("data_zip",type=Path); p.add_argument("--output",type=Path,default=Path("cuad_report.json")); args=p.parse_args()
    with zipfile.ZipFile(args.data_zip) as z: raw=z.read("test.json")
    report=benchmark(raw); args.output.write_text(json.dumps(report,separators=(",",":")))
    print(json.dumps({k:v for k,v in report.items() if k!="per_query"},indent=2))
