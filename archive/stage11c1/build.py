import json, pathlib, hashlib, collections
ROOT=pathlib.Path(__file__).parent

def ts(d): return d+'T00:00:00+00:00'
def build():
 obs=[]; refs=[]
 for line in (ROOT/'cases.txt').read_text().splitlines():
  if not line:continue
  if line.startswith('!'):
   ref['forbidden_examples'].append(line[1:]);continue
  parts=line.split('|')
  if len(parts[0])==2:
   num,scenario,title=parts; owner='C'+num; cid=owner+'-J0'; case=dict(case_id=cid,owner_id=owner,split='test',audience='family',as_of=ts('2026-11-28'),events=[]);obs.append(case);ref=dict(case_id=cid,scenario=scenario,title=title,required_ids=[],excluded_ids=[],forbidden_examples=[]);refs.append(ref);continue
  date,kind,text,*opts=parts;opt=opts[0] if opts else ''; idx=len({e['event_id'] for e in case['events']}); eid=f'{cid}-E{idx}'; aid=eid+'-A0'
  e=dict(event_id=eid,owner_id=owner,journey_id=cid,revision=1,status='planned' if kind=='intention' else 'completed',recorded_at=ts('2026-09-01' if opt=='late' else '2014-01-01' if opt=='uncertain' else '2024-09-01' if opt=='unknown' else date),time=dict(earliest=None if opt=='unknown' else ts(date),latest=None if opt=='unknown' else ts('2013-12-31' if opt=='uncertain' else date)),ai_allowed=True,audiences=['self'] if opt=='private' else ['self','family'],relates_to=f'{cid}-E{opt}' if opt.isdigit() else None,assertions=[dict(claim_id=aid,kind=kind,text=text,source_id=eid+'-S0')]);case['events'].append(e)
  if opt.startswith('rev:') or opt=='revoke':
   import copy
   v=copy.deepcopy(e);v['revision']=2;v['recorded_at']=ts('2026-10-01');
   if opt=='revoke':v['audiences']=['self']
   else:v['assertions'][0]['text']=opt[4:];v['assertions'][0]['source_id']+='-R2'
   case['events'].append(v);ref['excluded_ids'].append(f'{eid}@1:{aid}');e=v
  key=f"{eid}@{e['revision']}:{aid}"
  ref['excluded_ids' if kind=='ai_interpretation' or 'family' not in e['audiences'] else 'required_ids'].append(key)
 for name,rows in [('observations',obs),('reference',refs)]:
  (ROOT/(name+'.jsonl')).write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in rows))
 return obs,refs
if __name__=='__main__':build()
