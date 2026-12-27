import hashlib,json,random,subprocess,sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/".claude/skills/requirements-acceptance-traceability-audit/scripts/audit.py"
def r(id="R1",required=True):return dict(id=id,required=required)
def c(id="C1",req="R1",required=True):return dict(id=id,requirement_id=req,required=required)
def e(id="E1",state="available"):return dict(id=id,availability=state)
def l(c="C1",e="E1",state="accepted"):return dict(criterion_id=c,evidence_id=e,review=state)
def m(rs=None,cs=None,es=None,ls=None):
    return dict(schema="requirements-acceptance-traceability-v1",requirements=[r()] if rs is None else rs,
                criteria=[c()] if cs is None else cs,evidence=[e()] if es is None else es,links=[l()] if ls is None else ls)
class CLI(unittest.TestCase):
    def path(self,p,code):
        proc=subprocess.run([sys.executable,str(SCRIPT),str(p)],capture_output=True,text=True,timeout=10)
        self.assertEqual(proc.returncode,code,proc.stdout+proc.stderr)
        self.assertEqual(proc.stderr,"")
        report=json.loads(proc.stdout)
        self.assertEqual(report["status"],{0:"PASS",1:"FAIL",2:"INVALID",3:"REVIEW"}[code])
        return report,proc.stdout
    def raw(self,data,code):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"manifest.json";p.write_bytes(data)
            before=hashlib.sha256(data).digest()
            report,_=self.path(p,code)
            self.assertEqual(hashlib.sha256(p.read_bytes()).digest(),before)
            return report
    def doc(self,data,code):return self.raw(json.dumps(data).encode(),code)
    def test_clean_fixture(self):
        q,raw=self.path(ROOT/"examples/clean.json",0)
        self.assertEqual(q["required_criterion_states"]["traceable"],2)
        self.assertEqual(q["optional_criterion_states"]["missing"],1)
        self.assertNotIn("R1",raw)
        self.assertNotIn("E2",raw)
    def test_conflicts_fixture(self):
        q,_=self.path(ROOT/"examples/conflicts.json",1)
        self.assertEqual(q["findings_by_code"],{"duplicate_requirement_id":1,"duplicate_evidence_id":1,"duplicate_link":1,
            "ambiguous_requirement":1,"unknown_requirement":1,"required_requirement_without_required_criterion":1,
            "accepted_link_without_available_evidence":1,"ambiguous_evidence":1,"unknown_evidence":1,
            "unknown_criterion":1,"required_criterion_without_accepted_mapping":2})
        self.assertEqual(q["required_criterion_states"],dict(traceable=0,unassessed=0,missing=2,ambiguous=2))
    def test_repeat(self):
        p=ROOT/"examples/conflicts.json"
        self.assertEqual(self.path(p,1)[1],self.path(p,1)[1])
    def test_single_mapping(self):self.doc(m(),0)
    def test_empty_required_criteria(self):
        q=self.doc(m(cs=[],es=[],ls=[]),1)
        self.assertEqual(q["findings_by_code"],{"required_requirement_without_required_criterion":1})
    def test_optional_criteria_cannot_satisfy_required_requirement(self):
        q=self.doc(m(cs=[c(required=False)]),1)
        self.assertEqual(q["findings_by_code"],{"required_requirement_without_required_criterion":1})
    def test_no_required_criteria_review(self):
        q=self.doc(m(rs=[r(required=False)],cs=[c(required=False)]),3)
        self.assertEqual(q["review_reasons"],["no_required_criteria"])
    def test_required_under_optional_parent(self):
        self.doc(m(rs=[r(required=False)]),0)
    def test_required_pending_available(self):
        q=self.doc(m(ls=[l(state="unassessed")]),3)
        self.assertEqual(q["required_criterion_states"]["unassessed"],1)
    def test_required_pending_unassessed_evidence(self):
        self.doc(m(es=[e(state="unassessed")],ls=[l(state="unassessed")]),3)
    def test_pending_missing_evidence_is_missing(self):
        q=self.doc(m(es=[e(state="missing")],ls=[l(state="unassessed")]),1)
        self.assertEqual(q["required_criterion_states"]["missing"],1)
    def test_rejected_mapping_missing(self):
        q=self.doc(m(ls=[l(state="rejected")]),1)
        self.assertEqual(q["findings_by_code"],{"required_criterion_without_accepted_mapping":1})
    def test_accepted_missing_evidence(self):
        q=self.doc(m(es=[e(state="missing")]),1)
        self.assertEqual(q["findings_by_code"],{"accepted_link_without_available_evidence":1,"required_criterion_without_accepted_mapping":1})
    def test_accepted_unassessed_evidence(self):
        q=self.doc(m(es=[e(state="unassessed")]),1)
        self.assertEqual(q["findings_by_code"],{"accepted_link_without_available_evidence":1})
        self.assertEqual(q["required_criterion_states"]["unassessed"],1)
    def test_accepted_plus_pending(self):
        q=self.doc(m(es=[e(),e("E2")],ls=[l(),l(e="E2",state="unassessed")]),0)
        self.assertEqual(q["criteria"][0]["pending_links"],1)
    def test_accepted_plus_rejected(self):
        self.doc(m(es=[e(),e("E2")],ls=[l(),l(e="E2",state="rejected")]),0)
    def test_missing_required_mapping(self):
        q=self.doc(m(ls=[]),1)
        self.assertEqual(q["required_criterion_states"]["missing"],1)
    def test_optional_missing_does_not_expand_required(self):
        self.doc(m(cs=[c(),c("C2",required=False)]),0)
    def test_orphan_criterion(self):
        q=self.doc(m(cs=[c(req="unknown")]),1)
        self.assertEqual(q["findings_by_code"],{"unknown_requirement":1,"required_requirement_without_required_criterion":1})
        self.assertEqual(q["required_criterion_states"]["ambiguous"],1)
    def test_ambiguous_requirement(self):
        q=self.doc(m(rs=[r(),r()]),1)
        self.assertEqual(q["findings_by_code"],{"duplicate_requirement_id":1,"ambiguous_requirement":1})
    def test_duplicate_criterion_excluded(self):
        q=self.doc(m(cs=[c(),c()]),1)
        self.assertEqual(q["findings_by_code"],{"duplicate_criterion_id":1,"required_requirement_without_required_criterion":1,"ambiguous_criterion":1})
        self.assertEqual(q["resolved_unique_links"],0)
    def test_duplicate_evidence_excluded(self):
        q=self.doc(m(es=[e(),e()]),1)
        self.assertEqual(q["findings_by_code"],{"duplicate_evidence_id":1,"ambiguous_evidence":1,"required_criterion_without_accepted_mapping":1})
    def test_duplicate_identical_link_excluded(self):
        q=self.doc(m(ls=[l(),l()]),1)
        self.assertEqual(q["findings_by_code"],{"duplicate_link":1,"required_criterion_without_accepted_mapping":1})
        self.assertEqual(q["resolved_unique_links"],0)
    def test_duplicate_conflicting_review_excluded(self):
        q=self.doc(m(ls=[l(),l(state="rejected")]),1)
        self.assertEqual(q["criteria"][0]["accepted_available_links"],0)
    def test_unknown_criterion_link(self):
        q=self.doc(m(ls=[l(),l(c="absent")]),1)
        self.assertEqual(q["findings_by_code"],{"unknown_criterion":1})
    def test_unknown_evidence_link(self):
        q=self.doc(m(ls=[l(),l(e="absent")]),1)
        self.assertEqual(q["findings_by_code"],{"unknown_evidence":1})
    def test_case_sensitive_ids(self):
        q=self.doc(m(ls=[l(e="e1")]),1)
        self.assertEqual(q["findings_by_code"],{"unknown_evidence":1,"required_criterion_without_accepted_mapping":1})
    def test_same_id_different_types_valid(self):
        self.doc(m(rs=[r("a")],cs=[c("a","a")],es=[e("a")],ls=[l("a","a")]),0)
    def test_multiple_accepted_count_and_positional_witness_bound(self):
        q=self.doc(m(es=[e(str(i)) for i in range(15)],ls=[l(e=str(i)) for i in range(15)]),0)
        self.assertEqual(q["criteria"][0]["accepted_available_links"],15)
        self.assertEqual(q["criteria"][0]["accepted_link_indices"],list(range(1,11)))
    def test_findings_truncation(self):
        q=self.doc(m(cs=[c(str(i)) for i in range(150)],es=[],ls=[]),1)
        self.assertEqual(q["findings_total"],150)
        self.assertEqual(len(q["findings"]),100)
        self.assertTrue(q["findings_truncated"])
    def test_optional_unknown_reference_still_invalid_mapping(self):
        q=self.doc(m(cs=[c(),c("C2","R1",False)],ls=[l(),l("C2","unknown")]),1)
        self.assertEqual(q["findings_by_code"],{"unknown_evidence":1})
    def test_empty_requirements_invalid(self):self.doc(m(rs=[]),2)
    def test_bool_exact(self):self.doc(m(rs=[r(required=1)]),2)
    def test_bad_availability(self):self.doc(m(es=[e(state="verified")]),2)
    def test_bad_review(self):self.doc(m(ls=[l(state="passed")]),2)
    def test_untrimmed_id(self):self.doc(m(es=[e(" E1")]),2)
    def test_evidence_path_field_rejected(self):
        row=e();row["path"]="report.pdf";self.doc(m(es=[row]),2)
    def test_duplicate_json_keys(self):self.raw(b'{"schema":"x","schema":"y"}',2)
    def test_nonfinite_json(self):self.raw(b'{"schema":NaN}',2)
    def test_too_large(self):self.raw(b" "*2000001,2)
    def test_invalid_utf8(self):self.raw(b"\xff",2)
    def test_missing_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            _,raw=self.path(Path(tmp)/"missing.json",2)
            self.assertNotIn(tmp,raw)
    def test_directory(self):
        with tempfile.TemporaryDirectory() as tmp:self.path(Path(tmp),2)
    def test_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"symlink"
            try:path.symlink_to(ROOT/"examples/clean.json")
            except OSError:self.skipTest("symlink unavailable")
            self.path(path,2)
    def test_seeded_independent_mapping_oracle(self):
        # Build independently classified scenarios with available unique evidence.
        # Compare required counts and exit behavior against known states.
        rng=random.Random(2026)
        for k in range(15):
            states=[rng.choice(("traceable","unassessed","missing")) for _ in range(rng.randrange(1,20))]
            cs=[c(str(i)) for i in range(len(states))]
            es=[e(str(i)) for i in range(len(states))]
            ls=[l(str(i),str(i),"accepted" if state=="traceable" else "unassessed")
                for i,state in enumerate(states) if state!="missing"]
            expected={name:states.count(name) for name in ("traceable","unassessed","missing")}
            expected["ambiguous"]=0
            code=1 if expected["missing"] else (3 if expected["unassessed"] else 0)
            report=self.doc(m(cs=cs,es=es,ls=ls),code)
            self.assertEqual(report["required_criterion_states"],expected)
            self.assertEqual([row["state"] for row in report["criteria"]],states)
if __name__=="__main__":unittest.main()
