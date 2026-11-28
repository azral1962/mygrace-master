"""Synthetic-only, local, trusted-process prototype. No network or authentication."""
import json, re, sqlite3, os, secrets
from datetime import datetime, timezone
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
PURPOSES={'participation','local_ai','research_metrics','independent_review','audio','excerpts','reuse'}
KINDS={'event','role_graph','story','state','metrics','review','audio','excerpt'}
ALLOWED={'local_ai':{'event'},'research_metrics':{'metrics'},'independent_review':{'event','story','review'},'audio':{'audio'},'excerpts':{'excerpt'},'reuse':{'metrics','review'}}
METRICS={'period','condition','topic_set','completed','approved','A1','A2','A3','G1','G2','G3','M1','B1','P1','total_seconds','review_seconds','questions','corrections','missing_reason_code','assistance_code'}
def now():return datetime.now(timezone.utc).isoformat()
class Vault:
 def __init__(self,path,key):
  self.cipher=AESGCM(key); self.db=sqlite3.connect(path); os.chmod(path,0o600)
  self.db.execute('PRAGMA foreign_keys=ON');self.db.execute('PRAGMA secure_delete=ON')
  self.db.executescript('''CREATE TABLE IF NOT EXISTS subjects(id TEXT PRIMARY KEY,active INTEGER NOT NULL); CREATE TABLE IF NOT EXISTS consent(owner TEXT,purpose TEXT,allowed INTEGER,version TEXT,stamp TEXT,PRIMARY KEY(owner,purpose)); CREATE TABLE IF NOT EXISTS records(id TEXT PRIMARY KEY,owner TEXT,kind TEXT,nonce BLOB,data BLOB); CREATE TABLE IF NOT EXISTS deps(parent TEXT REFERENCES records(id),child TEXT REFERENCES records(id),PRIMARY KEY(parent,child)); CREATE TABLE IF NOT EXISTS audit(seq INTEGER PRIMARY KEY,owner TEXT,action TEXT,purpose TEXT,stamp TEXT);''')
 def close(self):self.db.close()
 def log(self,o,a,p=''):self.db.execute('INSERT INTO audit(owner,action,purpose,stamp) VALUES(?,?,?,?)',(o,a,p,now()))
 def register(self,o):
  if not re.fullmatch(r'SYN-[A-Za-z0-9-]{1,24}',o):raise ValueError('synthetic IDs only')
  with self.db:self.db.execute('INSERT INTO subjects VALUES(?,1)',(o,));self.log(o,'register')
 def active(self,o):
  if self.db.execute('SELECT active FROM subjects WHERE id=?',(o,)).fetchone()!=(1,):raise PermissionError('inactive or unknown')
 def consent(self,o,p,allowed,version):
  self.active(o)
  if p not in PURPOSES or type(allowed) is not bool or not re.fullmatch(r'[A-Za-z0-9_.-]{1,40}',version):raise ValueError('invalid consent')
  with self.db:
   self.db.execute('INSERT OR REPLACE INTO consent VALUES(?,?,?,?,?)',(o,p,int(allowed),version,now()));self.log(o,'grant' if allowed else 'revoke',p)
 def permitted(self,o,p):
  self.active(o)
  return all(self.db.execute('SELECT allowed FROM consent WHERE owner=? AND purpose=?',(o,x)).fetchone()==(1,) for x in {'participation',p})
 def require(self,o,p):
  if not self.permitted(o,p):raise PermissionError('consent absent or revoked')
 def row(self,o,r):
  x=self.db.execute('SELECT kind,nonce,data FROM records WHERE owner=? AND id=?',(o,r)).fetchone()
  if x is None:raise KeyError('record unavailable')
  return x
 def put(self,o,kind,payload,parents=()):
  self.require(o,'participation')
  if kind not in KINDS:raise ValueError('invalid kind')
  if kind in {'role_graph','story','state','review','excerpt'} and not parents:raise ValueError('provenance required')
  if kind=='audio':self.require(o,'audio')
  if kind=='excerpt':self.require(o,'excerpts')
  if kind=='review':self.require(o,'independent_review')
  if kind=='metrics':
   self.require(o,'research_metrics')
   if not isinstance(payload,dict) or not set(payload)<=METRICS:raise ValueError('metrics schema')
   for k,v in payload.items():
    if k=='condition':valid=v in ('H1','H2')
    elif k=='topic_set':valid=v in ('X','Y')
    elif k in ('A1','A2','A3','G1','G2','G3','M1','B1','P1'):valid=type(v) is int and 1<=v<=5
    elif k=='period':valid=type(v) is int and v in (1,2)
    elif k in ('completed','approved','assistance_code'):valid=type(v) is int and v in (0,1)
    elif k=='missing_reason_code':valid=type(v) is int and 0<=v<=6
    elif k in ('questions','corrections'):valid=type(v) is int and 0<=v<=100000
    else:valid=type(v) in (int,float) and 0<=v<=1e7
    if not valid:raise ValueError('metrics value')
  for p in parents:self.row(o,p)
  r=secrets.token_hex(16);n=os.urandom(12);aad=json.dumps([o,r,kind]).encode();data=self.cipher.encrypt(n,json.dumps(payload,ensure_ascii=False,allow_nan=False).encode(),aad)
  with self.db:
   self.db.execute('INSERT INTO records VALUES(?,?,?,?,?)',(r,o,kind,n,data));self.db.executemany('INSERT INTO deps VALUES(?,?)',[(p,r) for p in set(parents)]);self.log(o,'store',kind)
  return r
 def read(self,o,r,purpose):
  self.require(o,purpose);kind,n,data=self.row(o,r)
  if kind not in ALLOWED.get(purpose,set()):raise PermissionError('purpose scope')
  result=json.loads(self.cipher.decrypt(n,data,json.dumps([o,r,kind]).encode()))
  with self.db:self.log(o,'read',purpose)
  return result
 def owner_read(self,o,r):
  self.require(o,'participation');kind,n,data=self.row(o,r)
  result=json.loads(self.cipher.decrypt(n,data,json.dumps([o,r,kind]).encode()))
  with self.db:self.log(o,'owner_read',kind)
  return result
 def delete(self,o,r):
  self.active(o);self.row(o,r)
  ids=[x[0] for x in self.db.execute('WITH RECURSIVE d(id) AS (SELECT ? UNION SELECT child FROM deps JOIN d ON parent=d.id) SELECT id FROM d',(r,))]
  with self.db:
   for i in ids:self.db.execute('DELETE FROM deps WHERE parent=? OR child=?',(i,i))
   for i in ids:self.db.execute('DELETE FROM records WHERE owner=? AND id=?',(o,i))
   self.log(o,'delete_cascade')
  return len(ids)
 def withdraw(self,o):
  self.active(o)
  with self.db:
   self.db.execute('DELETE FROM deps WHERE parent IN (SELECT id FROM records WHERE owner=?) OR child IN (SELECT id FROM records WHERE owner=?)',(o,o));self.db.execute('DELETE FROM records WHERE owner=?',(o,));self.db.execute('DELETE FROM consent WHERE owner=?',(o,));self.db.execute('UPDATE subjects SET active=0 WHERE id=?',(o,));self.log(o,'withdraw')
