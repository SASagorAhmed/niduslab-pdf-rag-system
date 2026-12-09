import json,shutil,re
from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import nullcontext
from dataclasses import asdict
from app.config import CHROMA_DIR
from app.retriever import open_retriever
from app.answer_generator import GroundedAnswerGenerator, open_gemini, build_ranker, normalize, ModelAnswer
from app.cross_encoder import load
from app.retrieval_experiment import LexicalIndex,retrieve_cross_reranked
from app.evidence_audit_8_2 import load_cases
from app.retrieval_evaluation import resolve_gold,expected_rank,metrics
from evaluation.phase13_qa import protected
import os

class Probe:
 def __init__(self, provider):
  self.provider=provider
  self.calls=[]
 def generate(self,question,evidence):
  data={"parents":evidence}
  self.calls.append(data)
  if self.provider is None: return '{"status":"insufficient","claims":[]}'
  try: raw=self.provider.generate(question,evidence)
  except Exception as exc:
   data["provider_status"]=getattr(exc,"status",None)
   raise
  data["draft"]=raw
  allowed={e["source_id"]:e["text"] for e in evidence}
  try:
   model=ModelAnswer.model_validate_json(raw)
   data["checks"]=[{"claim":c.text,"id":e.source_id,"quote":e.quote,"id_allowed":e.source_id in allowed,
     "exact_quote":normalize(e.quote) in allowed.get(e.source_id,"")} for c in model.claims for e in c.evidence]
  except ValueError:
   data["invalid_json_schema"]=True
  return raw

def unique(hits):
 result={}
 for hit in hits: result.setdefault(hit.parent["id"],hit)
 return list(result.values())

queries={
 "F05":"What happens to the path when the learning rate changes from 0.1 to 0.6 in the contour plots?",
 "ML1":"What is ML?",
 "ML2":"What does ML stand for?",
 "ML3":"Define machine learning.",
 "ML4":"Explain machine learning in simple terms.",
 "ML5":"What is machine language?",
 "JOINT1":"What does overfitting do to training versus new-data performance, and what does adding one to every feature count prevent in a Naïve Bayes classifier?",
 "JOINT2":"Which algorithms are slow to scale to big data, and does the loan tree approve income above 40k with a debt ratio of 0.5?",
 "JOINT3":"How does Ridge differ from Lasso on exact zero weights, and what is subtracted from the old weights in the gradient-descent equation?",
 "SYN":"How does memorising noise in a training sample affect performance on unseen examples?",
 "AMB":"How does it work?",
 "TABLE":"Which algorithms are slow to scale to big data?",
 "FIGURE":"In the ROC curves figure, what are the AUCs for k-NN and logistic regression?",
 "FORMULA":"What does the gradient-descent equation subtract from the old weights?",
 "FALSE":"Does ridge regression set weights to exactly zero?",
 "OUT":"What are the exact numerical initial means and covariance matrices for the Gaussian mixture used in the chapter?"
}
before=protected()
live=os.getenv("NIDUS_SUPP_LIVE")=="1"
with TemporaryDirectory() as t:
 index=shutil.copytree(CHROMA_DIR,Path(t)/"index")
 with open_retriever(index) as r:
  cross=load()
  lex=LexicalIndex(r.segments.values())
  def rerank(q,k=5): return retrieve_cross_reranked(r,cross,lex,q,top_k=k)
  def diverse(q,k=5): return unique(rerank(q,len(r.segments)))[:k]
  modes={"hybrid":lambda q,k:r.retrieve(q,top_k=k),"cross":rerank,"multi_parent":diverse}
  report={"mode":"live" if live else "offline","queries":{}}
  if not live:
   ranks={k:[] for k in modes}
   for case in load_cases():
    gold=resolve_gold(case,r.parents.values())
    if not gold: continue
    q=case["question"]
    for name,fn in modes.items(): ranks[name].append(expected_rank(fn(q,len(r.segments)),gold))
   report["metrics"]={k:metrics(v) for k,v in ranks.items()}
  for key,q in queries.items():
   if live and key in {"SYN","AMB","TABLE","FIGURE","FORMULA","FALSE","OUT"}:continue
   entry={"question":q}
   for name,fn in modes.items():
    hits=fn(q,5)
    entry[name]=[{"parent":h.parent["id"],"child":h.segment["id"],"page":h.parent["pdf_page"],"section":h.parent["section"],"label":h.parent["label"],"score":h.rank_score} for h in hits]
   report["queries"][key]=entry
  with (open_gemini() if live else nullcontext(None)) as provider:
   for key,entry in report["queries"].items():
    probe=Probe(provider)
    generator=GroundedAnswerGenerator(r,probe,rerank)
    result=generator.answer(entry["question"])
    entry["result"]=asdict(result)
    entry["model_inputs"]=probe.calls
    print(key,result.status,[(c["page"],c["label"]) for c in result.sources],len(probe.calls[0]["parents"]) if probe.calls else 0,flush=True)
assert before==protected()
report["protected_files_count"]=len(before)
with Path("evaluation/phase13_supplement_"+report["mode"]+".json").open("x",encoding="utf-8") as f:json.dump(report,f,indent=2,ensure_ascii=False)
print(report.get("metrics"),flush=True)
