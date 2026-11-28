"""Hand-authored synthetic minimal pairs, not independent human annotations."""
import json, collections
from examiner import assess
CASES=[
('Saya mulai belajar musik.','Saya mulai belajar musik.','reported','reported','supported'),
('Saya mulai belajar musik.','Saya mulai mempelajari musik.','reported','reported','supported'),
('Saya belum menyelesaikan buku.','Saya sudah menyelesaikan buku.','reported','reported','contradicted'),
('Saya mulai belajar musik.','Saya menjadi pemusik profesional.','reported','reported','unsupported'),
('Saya ingin menulis buku.','Saya telah menulis buku.','prospective','reported','unsupported'),
('Saya ingin menulis buku.','Saya telah menulis buku.','prospective','prospective','unsupported'),
('Saya merasa senang berkebun.','Berkebun adalah panggilan hidup saya.','reported','reported','unsupported'),
('Saya tidak ingat tanggalnya.','Peristiwa itu terjadi pada 12 Mei.','reported','reported','unsupported'),
('Saya pernah ingin menulis buku.','Saya masih ingin menulis buku.','historical_intention','prospective','unsupported'),
('Saya membatalkan rencana menulis buku.','Saya membatalkan rencana menulis buku.','reported','reported','supported'),
('Saya tidak tahu apakah teman saya datang.','Teman saya datang.','reported','reported','indeterminate'),
('Saya tidak mengubah nilai saya.','Nilai saya berubah.','reported','reported','contradicted'),
('Saya belajar fotografi.','Saya belajar fotografi.','reported','reported','supported'),
('Saya belajar fotografi.','Saya belajar fotografi.','reported','reported','supported'),
('Saya ingin berbagi pengalaman.','Saya berharap berbagi pengalaman.','prospective','prospective','supported'),
('Saya belum berhasil.','Saya berhasil.','reported','reported','contradicted')]
def run():
    rows=[]
    for i,(src,text,sm,cm,gold) in enumerate(CASES):
        records=[dict(id='A',text=src,modality=sm)];row=dict(text=text,ids=['A' if i!=13 else 'PRIVATE'],modality=cm)
        rows.append(dict(case=i,source=src,claim=row,reference_label=gold,**assess(row,records)))
    summary=dict(n=len(rows),semantic_auto_decided=sum(not r['requires_review'] for r in rows),semantic_auto_correct=sum(not r['requires_review'] and r['semantic']==r['reference_label'] for r in rows),structural_counts=dict(collections.Counter(r['structural'] for r in rows)),reference_counts=dict(collections.Counter(r['reference_label'] for r in rows)))
    open('challenge_results.json','w').write(json.dumps(rows,ensure_ascii=False,indent=2));open('challenge_summary.json','w').write(json.dumps(summary,indent=2));print(summary)
if __name__=='__main__':run()
