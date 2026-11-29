"""Local synthetic-only integration. One trusted process, one writer."""
import csv,io
from study import Study,FIELDS

class VaultStudy:
    def __init__(self,vault,participant,period,condition,topic,backend_fn=None):
        self.v=vault; self.owner=participant
        self.s=Study(participant,period,condition,topic,backend_fn)
        if not self.v.db.execute('SELECT 1 FROM subjects WHERE id=?',(participant,)).fetchone():
            self.v.register(participant)
        self.v.active(participant)
        self.events=[]; self.draft=None; self.metric=None; self.withdrawn=False
    def consent(self,purpose,allowed):
        if self.withdrawn: raise PermissionError('withdrawn')
        self.v.consent(self.owner,purpose,allowed,'synthetic-v1')
        if not allowed and purpose in ('participation','local_ai'):
            self._clear_draft(); self.s.events=[]; self.s.records=[]
        if not allowed and purpose in ('participation','research_metrics'):
            if self.metric:
                self.v.delete(self.owner,self.metric);self.metric=None
            self.s.scores={}
    def _clear_draft(self):
        if self.draft:
            self.v.delete(self.owner,self.draft);self.draft=None
            # The metric may have been deleted through its story dependency.
            if self.metric and not self.v.db.execute('SELECT 1 FROM records WHERE owner=? AND id=?',(self.owner,self.metric)).fetchone():self.metric=None
        self.s.rows=[];self.s.records=[];self.s.context_info={};self.s.approval=None
        self.s.review_started=None;self.s.review_ended=None;self.s.telemetry={}
        self.s.generation_manifest={};self.s.prepared=None
    def _require(self,p='participation'):
        self.v.require(self.owner,p)
    def _load(self,p=None):
        self._require(p or 'participation')
        return [self.v.read(self.owner,i,p) if p else self.v.owner_read(self.owner,i) for i in self.events]
    def add(self,text,kind,date=''):
        self._require();self.s.active();self.s.events=self._load();self.s.add(text,kind,date)
        try: r=self.v.put(self.owner,'event',self.s.events[-1])
        except Exception:
            self.s.events=self._load();self._clear_draft();raise
        self.events.append(r);self._clear_draft()
    def correct(self,event_id,text):
        self._require();self.s.active();self.s.events=self._load();self.s.correct(event_id,text)
        try:r=self.v.put(self.owner,'event',self.s.events[-1])
        except Exception:
            self.s.events=self._load();self._clear_draft();raise
        self.events.append(r);self._clear_draft()
    def generate(self):
        self._require('local_ai'); self.s.active();self._clear_draft();self.s.events=self._load('local_ai')
        try:
            self.s.generate();self._require('local_ai')
            self._save_draft()
        except Exception:
            self._clear_draft();raise
    def _save_draft(self):
        self._require('local_ai')
        old=self.draft
        self.draft=self.v.put(self.owner,'story',{'rows':self.s.rows,'approval':self.s.approval,'story':self.s.story(),'context':self.s.context_info,'generation_manifest':self.s.generation_manifest},self.events)
        if old:self.v.delete(self.owner,old)
    def review(self,*args):
        self._require('local_ai');self.s.review(*args)
        try:self._save_draft()
        except Exception:self._clear_draft();raise
    def approve(self):
        self._require('local_ai');self.s.events=self._load('local_ai');text=self.s.approve()
        try:self._save_draft()
        except Exception:self._clear_draft();raise
        return text
    def provenance(self):
        self._require('local_ai')
        if not self.draft:raise PermissionError('no current draft')
        return self.v.owner_read(self.owner,self.draft)['generation_manifest']
    def remove(self):
        self._require();self.s.active();self._clear_draft()
        for r in self.events:self.v.delete(self.owner,r)
        self.events=[];self.s.remove()
    def finish(self,scores,reason='',assistance=''):
        self._require();self._require('research_metrics')
        # No free text is exported or persisted. Missing data retains explicit categorical codes.
        reasons={'','generation_error','defer_stop','all_rejected','quarantine','withdrawn','other'}
        reason=reason if reason in reasons else 'other'; assistance='yes' if assistance else ''
        self.s.finish(scores,reason,assistance)
        row=next(csv.DictReader(io.StringIO(self.s.export())))
        payload={k:(v if k in ('condition','topic_set') else float(v) if k in ('total_seconds','review_seconds') else int(v)) for k,v in row.items() if k not in ('participant_id','missing_reason','assistance') and v!=''}
        # Use fixed categorical codes represented as numeric values, not narrative text.
        payload['missing_reason_code']=['','generation_error','defer_stop','all_rejected','quarantine','withdrawn','other'].index(row['missing_reason'] if row['missing_reason'] in reasons else 'other')
        payload['assistance_code']=int(bool(assistance))
        self.metric=self.v.put(self.owner,'metrics',payload,self.events+([self.draft] if self.draft else []))
    def export(self):
        self._require('research_metrics')
        if not self.metric:raise PermissionError('no authorized metrics')
        m=self.v.read(self.owner,self.metric,'research_metrics');m['participant_id']=self.owner
        m['missing_reason']=['','generation_error','defer_stop','all_rejected','quarantine','withdrawn','other'][m.pop('missing_reason_code')]
        m['assistance']='yes' if m.pop('assistance_code') else ''
        f=io.StringIO();w=csv.DictWriter(f,fieldnames=FIELDS);w.writeheader();w.writerow(m);return f.getvalue()
    def withdraw(self):
        self.v.withdraw(self.owner);self.withdrawn=True;self.events=[];self.draft=None;self.metric=None
        self.s.events=[];self.s.rows=[];self.s.records=[];self.s.context_info={};self.s.approval=None;self.s.telemetry={};self.s.scores={};self.s.finished=True
        self.s.generation_manifest={};self.s.prepared=None
