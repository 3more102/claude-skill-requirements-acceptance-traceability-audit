#!/usr/bin/env python3
"""Audit explicit requirement/criterion/evidence traceability, not system acceptance."""
import argparse
from collections import defaultdict
import json
import os
import stat
import sys

MAX_BYTES=2_000_000
MAX_RECORDS=20000
MAX_LINKS=50000

class Invalid(ValueError):
    pass

def unique(pairs):
    result={}
    for key,value in pairs:
        if key in result: raise Invalid("duplicate JSON key")
        result[key]=value
    return result

def nonfinite(_):
    raise Invalid("nonfinite JSON constant")

def load(path):
    if os.path.islink(path): raise Invalid("input must be a regular file, not a symlink")
    flags=os.O_RDONLY|getattr(os,"O_BINARY",0)|getattr(os,"O_NONBLOCK",0)|getattr(os,"O_NOFOLLOW",0)
    with os.fdopen(os.open(path,flags),"rb") as f:
        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode): raise Invalid("input must be a regular file")
        raw=f.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES: raise Invalid("input byte limit exceeded")
    return json.loads(raw.decode("utf-8"),object_pairs_hook=unique,parse_constant=nonfinite)

def shape(obj,keys):
    if type(obj)!=dict or set(obj)!=set(keys.split()): raise Invalid("unsupported or missing fields")

def ident(v):
    if type(v)!=str or not 1<=len(v)<=200 or v.strip()!=v or not v.strip() or not all(c.isprintable() for c in v):
        raise Invalid("ID must be a trimmed printable string (1–200 characters)")
    return v

def enum(v,allowed):
    if type(v)!=str or v not in allowed: raise Invalid("unsupported declared state")
    return v

def boolean(v):
    if type(v)!=bool: raise Invalid("required must be a JSON boolean")
    return v

def arr(v,limit=MAX_RECORDS):
    if type(v)!=list or len(v)>limit: raise Invalid("invalid or oversized array")
    return v

def audit(doc):
    shape(doc,"schema requirements criteria evidence links")
    if doc["schema"]!="requirements-acceptance-traceability-v1":
        raise Invalid("unsupported schema")
    requirements=arr(doc["requirements"])
    criteria=arr(doc["criteria"])
    evidence=arr(doc["evidence"])
    links=arr(doc["links"],MAX_LINKS)
    if not requirements: raise Invalid("requirements inventory must be nonempty")
    rp,cp,ep,lp=defaultdict(list),defaultdict(list),defaultdict(list),defaultdict(list)
    reqs,crits,evs,lks=[],[],[],[]
    findings,counts=[],{}
    def issue(code,**fields):
        counts[code]=counts.get(code,0)+1
        if len(findings)<100: findings.append(dict(code=code,**fields))
    def index_record(mapping,key,i,kind):
        mapping[key].append(i)
        if len(mapping[key])>1:
            issue("duplicate_"+kind,record_index=i,first_index=mapping[key][0])
    for i,row in enumerate(requirements,1):
        shape(row,"id required")
        key=ident(row["id"])
        index_record(rp,key,i,"requirement_id")
        reqs.append((key,boolean(row["required"])))
    for i,row in enumerate(criteria,1):
        shape(row,"id requirement_id required")
        key,req=ident(row["id"]),ident(row["requirement_id"])
        index_record(cp,key,i,"criterion_id")
        crits.append((key,req,boolean(row["required"])))
    for i,row in enumerate(evidence,1):
        shape(row,"id availability")
        key=ident(row["id"])
        index_record(ep,key,i,"evidence_id")
        evs.append((key,enum(row["availability"],("available","missing","unassessed"))))
    for i,row in enumerate(links,1):
        shape(row,"criterion_id evidence_id review")
        c,e=ident(row["criterion_id"]),ident(row["evidence_id"])
        index_record(lp,(c,e),i,"link")
        lks.append((c,e,enum(row["review"],("accepted","rejected","unassessed"))))
    parent={}
    required_per_req=defaultdict(int)
    for i,(key,r,required) in enumerate(crits,1):
        candidates=rp.get(r,[])
        if not candidates: issue("unknown_requirement",criterion_index=i)
        elif len(candidates)!=1: issue("ambiguous_requirement",criterion_index=i)
        elif len(cp[key])==1:
            parent[i]=candidates[0]
            if required: required_per_req[candidates[0]]+=1
    for i,(key,required) in enumerate(reqs,1):
        if required and len(rp[key])==1 and not required_per_req[i]:
            issue("required_requirement_without_required_criterion",requirement_index=i)
    accepted=defaultdict(list)
    pending=defaultdict(int)
    resolved_links=0
    for i,(c,e,review) in enumerate(lks,1):
        cs,es=cp.get(c,[]),ep.get(e,[])
        if not cs: issue("unknown_criterion",link_index=i)
        elif len(cs)!=1: issue("ambiguous_criterion",link_index=i)
        if not es: issue("unknown_evidence",link_index=i)
        elif len(es)!=1: issue("ambiguous_evidence",link_index=i)
        if len(cs)!=1 or len(es)!=1 or len(lp[(c,e)])!=1: continue
        ci,ei=cs[0],es[0]
        if ci not in parent: continue
        resolved_links+=1
        availability=evs[ei-1][1]
        if review=="accepted" and availability!="available":
            issue("accepted_link_without_available_evidence",link_index=i,criterion_index=ci,evidence_index=ei)
        if review=="accepted" and availability=="available":
            accepted[ci].append(i)
        elif review!="rejected" and availability!="missing":
            pending[ci]+=1
    required_states={"traceable":0,"unassessed":0,"missing":0,"ambiguous":0}
    optional_states=dict.fromkeys(required_states,0)
    results=[]
    for i,(_,_,required) in enumerate(crits,1):
        if i not in parent:
            state="ambiguous"
        elif accepted[i]:
            state="traceable"
        elif pending[i]:
            state="unassessed"
        else:
            state="missing"
        states=required_states if required else optional_states
        states[state]+=1
        if required and state=="missing":
            issue("required_criterion_without_accepted_mapping",criterion_index=i)
        results.append(dict(criterion_index=i,required=required,state=state,
                            accepted_available_links=len(accepted[i]),pending_links=pending[i],
                            accepted_link_indices=accepted[i][:10]))
    review=[]
    if not sum(required_states.values()): review.append("no_required_criteria")
    if required_states["unassessed"]: review.append("required_criteria_unassessed")
    n=sum(counts.values())
    return {
        "status":"FAIL" if n else ("REVIEW" if review else "PASS"),
        "scope":"declared evidence mapping only; not acceptance or system pass",
        "requirement_records":len(requirements),"criterion_records":len(criteria),
        "evidence_records":len(evidence),"link_records":len(links),
        "resolved_unique_links":resolved_links,
        "required_criterion_states":required_states,"optional_criterion_states":optional_states,
        "criteria":results,"review_reasons":review,
        "findings_total":n,"findings_by_code":counts,"findings_truncated":n>len(findings),"findings":findings,
    }

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest",help="caller-selected normalized local JSON")
    args=parser.parse_args()
    try: result=audit(load(args.manifest))
    except (Invalid,OSError,ValueError,RecursionError) as exc:
        print(json.dumps({"status":"INVALID","reason":str(exc) if isinstance(exc,Invalid) else "cannot read or parse input"},sort_keys=True))
        return 2
    print(json.dumps(result,sort_keys=True,indent=2))
    return {"PASS":0,"FAIL":1,"REVIEW":3}[result["status"]]
if __name__=="__main__": sys.exit(main())
