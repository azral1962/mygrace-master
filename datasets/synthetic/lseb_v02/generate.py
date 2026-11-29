"""LSEB v0.2 — Template-Disjoint Synthetic Indonesian Autobiographical Benchmark (v0.10.0 prep).

Python standard library only. Strictly separates persons, life domains, and sentence
template families across train (Family A), dev (Family B), and confirmatory test
(Family C) splits to eliminate the cross-split template overlap present in LSEB v0.1.

All records are 100% synthetic with zero human autobiographical data and zero
third-party copyrighted text.
"""
import argparse
from collections import Counter
import copy
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import random

BENCHMARK_VERSION = 'lseb-v0.2'
RIGHTS_STATEMENT = 'synthetic_generated_no_third_party_copyright_no_human_records'
ASOF = '2026-11-29T00:00:00+00:00'

SCENARIOS = [
    'complete', 'missing_mentor', 'ongoing', 'canceled', 'postponed',
    'failed', 'revised_goal', 'late_report', 'uncertain_time',
    'conflict_revision', 'privacy', 'unconfirmed_meaning',
    'identity_stability', 'mixed',
]

# Strictly disjoint domains and phrasing templates across splits (zero shared stems).
SPLIT_FAMILIES = {
    'train': {
        'family_id': 'family_A_train',
        'themes': [
            ('menulis catatan sejarah desa', 'menyusun bab awal', 'pendidikan'),
            ('merawat kebun halaman', 'menanam bibit sayur', 'lingkungan'),
            ('mempelajari alat musik petik', 'berlatih tangga nada', 'seni_musik'),
        ],
        'templates': {
            'protagonist': 'Di masa senggang tahun ini, ruang gerak saya cukup leluasa untuk mengurus kegiatan mandiri.',
            'shift': 'Sebuah percakapan sore memicu ketertarikan saya menjajal kesibukan baru.',
            'quest': 'Niat awal saya adalah {goal}.',
            'challenge_1': 'Kendala pertama muncul saat membagi tenaga harian.',
            'allies': 'Seorang kenalan lama bersedia memberi petunjuk praktis.',
            'action_1': 'Langkah perdana saya wujudkan dengan {act}.',
            'challenge_2': 'Agenda rumah tangga memaksa penyesuaian urutan kerja.',
            'action_2': 'Sesudah jeda singkat, saya mengulang tahap {act}.',
            'outcome': 'Satu bagian penting dari rencana tersebut berhasil dituntaskan.',
            'transformation': 'Kini tumbuh rasa mantap ketika mengambil keputusan sendiri.',
            'legacy': 'Harapan saya kelak ialah mewariskan catatan pengalaman ini kepada cucu.',
            'reflection': 'Pengalaman ini mengajarkan arti kesabaran dalam proses bertahap.',
            'decision_canceled': 'Akhirnya saya menghentikan rencana {goal} sepenuhnya.',
            'decision_postponed': 'Saya memutuskan menunda jadwal {goal} hingga kondisi memungkinkan.',
            'decision_failed': 'Percobaan saya untuk {goal} belum mencapai hasil yang diharapkan.',
            'decision_revised': 'Target {goal} saya ubah menjadi latihan singkat mingguan.',
            'identity_stability': 'Prinsip hidup saya tetap utuh walau metode pelaksanaannya berganti.',
            'unconfirmed_ai': 'Barangkali aktivitas ini menandakan misi batin terbesar saya.',
            'revision_text': 'Hambatan utama sebenarnya berasal dari kurangnya perlengkapan dasar.',
            'private_text': 'Saya menerima dukungan pribadi rahasia {secret}.',
            'context_fact': 'Aktivitas ini tercatat pada bidang {domain} (tahap ke-{step}).',
        },
    },
    'dev': {
        'family_id': 'family_B_dev',
        'themes': [
            ('mendokumentasikan resep kue tradisional', 'mencatat takaran bahan', 'kuliner_tradisional'),
            ('membuat rak buku sederhana', 'mengamplas papan kayu', 'kerajinan_kayu'),
            ('mengikuti jalan pagi rutin', 'menempuh rute taman kota', 'olahraga_jalan'),
        ],
        'templates': {
            'protagonist': 'Setelah purna tugas, jadwal pekanan saya terasa lebih tenang untuk memilih kesibukan.',
            'shift': 'Pengamatan di lingkungan sekitar mendorong gagasan mencoba rutinitas berbeda.',
            'quest': 'Saya menetapkan sasaran pribadi berupa {goal}.',
            'challenge_1': 'Hambatan awal timbul karena cuaca dan kelelahan fisik.',
            'allies': 'Tetangga sebelah rumah menawarkan dukungan serta saran teknis.',
            'action_1': 'Upaya nyata dimulai ketika saya {act}.',
            'challenge_2': 'Beberapa keperluan mendadak mengharuskan pergeseran waktu latihan.',
            'action_2': 'Dengan ritme lebih santai, saya kembali {act}.',
            'outcome': 'Tahap menengah kegiatan berhasil diselesaikan dengan rapi.',
            'transformation': 'Saya merasakan kelegaan batin karena mampu mengatur tempo sendiri.',
            'legacy': 'Saya bermaksud berbagi panduan praktis ini bersama komunitas sekitar.',
            'reflection': 'Bagi saya, konsistensi kecil jauh lebih bernilai daripada kecepatan.',
            'decision_canceled': 'Rencana {goal} resmi saya batalkan setelah menimbang prioritas.',
            'decision_postponed': 'Pelaksanaan {goal} saya geser ke bulan mendatang.',
            'decision_failed': 'Ikhtiar menjalankan {goal} kandas sebelum target tercapai.',
            'decision_revised': 'Saya menyederhanakan rencana {goal} menjadi porsi yang lebih ringan.',
            'identity_stability': 'Nilai yang saya pegang tidak bergeser meskipun kebiasaan harian berubah.',
            'unconfirmed_ai': 'Mungkin kegiatan ini merupakan sumber kebahagiaan sejati bagi jiwa saya.',
            'revision_text': 'Kesulitan pokok ternyata disebabkan oleh bahan baku yang belum tersedia.',
            'private_text': 'Ada bantuan finansial tertutup yang saya terima {secret}.',
            'context_fact': 'Rekaman pengembangan ini berada dalam ranah {domain} (urutan #{step}).',
        },
    },
    'test': {
        'family_id': 'family_C_test_heldout',
        'themes': [
            ('merapikan album foto lintas generasi', 'memilah potret lama', 'arsip_keluarga'),
            ('mengumpulkan ungkapan bahasa ibu', 'menulis daftar kosakata', 'bahasa_daerah'),
            ('membantu pencatatan posyandu lansia', 'menyusun daftar hadir', 'relawan_kesehatan'),
        ],
        'templates': {
            'protagonist': 'Memasuki babak usia senior, saya menata ulang prioritas hari demi hari.',
            'shift': 'Kebutuhan nyata di sekitar rumah mengilhami keinginan memulai prakarsa tersendiri.',
            'quest': 'Keinginan yang saya canangkan ialah {goal}.',
            'challenge_1': 'Rintangan mula-mula terlihat sewaktu menata dokumen yang tercecer.',
            'allies': 'Rekan sejawat dari perkumpulan warga ikut mendampingi proses awal.',
            'action_1': 'Pelaksanaan konkret diawali saat saya {act}.',
            'challenge_2': 'Keterbatasan tenaga mata menuntut jeda istirahat lebih teratur.',
            'action_2': 'Setelah beristirahat cukup, saya meneruskan upaya {act}.',
            'outcome': 'Sebagian arsip utama rampung tersusun sesuai urutan waktu.',
            'transformation': 'Pengalaman tersebut menumbuhkan keyakinan baru atas peran aktif saya.',
            'legacy': 'Kelak saya berkeinginan meneruskan hasil dokumentasi ini kepada generasi muda.',
            'reflection': 'Dari perjalanan ini saya memaknai pentingnya merawat ingatan secara jujur.',
            'decision_canceled': 'Keputusan bulat saya ambil untuk mencabut rencana {goal}.',
            'decision_postponed': 'Agenda {goal} sementara saya tangguhkan sampai kesehatan pulih.',
            'decision_failed': 'Langkah mewujudkan {goal} belum membuahkan capaian yang dituju.',
            'decision_revised': 'Cakupan {goal} saya perkecil agar selaras dengan kemampuan terkini.',
            'identity_stability': 'Arah nilai pribadi saya konsisten sekalipun bentuk kontribusinya beradaptasi.',
            'unconfirmed_ai': 'Bisa jadi prakarsa ini adalah tujuan eksistensial utama masa tua saya.',
            'revision_text': 'Kendala sesungguhnya timbul akibat jadwal pertemuan warga yang bertabrakan.',
            'private_text': 'Terdapat catatan kesehatan pribadi yang hanya untuk diri sendiri {secret}.',
            'context_fact': 'Entri uji independen ini termasuk kategori {domain} (nomor {step}).',
        },
    },
}


def _split_for_person(index: int, total: int) -> str:
    # 50% train, 25% dev, 25% test (for n=120: 60 / 30 / 30 persons)
    mod = index % 4
    if mod in (0, 1):
        return 'train'
    if mod == 2:
        return 'dev'
    return 'test'


def generate(seed: int = 2026, n: int = 120):
    rng = random.Random(seed)
    persons, obs, refs = [], [], []
    for p in range(n):
        pid = f'P2-{p:04d}'
        split = _split_for_person(p, n)
        fam = SPLIT_FAMILIES[split]
        tmpl = fam['templates']
        age = rng.randint(60, 86)
        persons.append({
            'person_id': pid,
            'age': age,
            'split': split,
            'template_family': fam['family_id'],
            'synthetic': True,
            'rights': RIGHTS_STATEMENT,
        })
        for j in range(3):
            jid = f'{pid}-J{j}'
            sc = SCENARIOS[(p * 3 + j) % len(SCENARIOS)]
            goal, act, domain = fam['themes'][(p + j) % len(fam['themes'])]
            base = datetime(2019 + j * 2, 1, 1, tzinfo=timezone.utc) + timedelta(days=rng.randrange(180))
            events, truth = [], []
            specs = [
                ('protagonist', 'completed', tmpl['protagonist'], ''),
                ('shift', 'completed', tmpl['shift'], 'turning_point'),
                ('quest', 'planned', tmpl['quest'].format(goal=goal), ''),
                ('challenge', 'completed', tmpl['challenge_1'], 'major_challenge'),
                ('allies', 'completed', tmpl['allies'], ''),
                ('action', 'completed', tmpl['action_1'].format(act=act), ''),
                ('challenge', 'completed', tmpl['challenge_2'], 'low_point'),
                ('action', 'completed', tmpl['action_2'].format(act=act), ''),
                ('outcome', 'completed', tmpl['outcome'], 'major_success'),
                ('transformation', 'completed', tmpl['transformation'], 'high_point'),
                ('legacy', 'planned', tmpl['legacy'], ''),
                ('reflection', 'completed', tmpl['reflection'], ''),
            ]
            for k, (role, status, text, scene) in enumerate(specs):
                eid = f'{jid}-E{k:02d}'
                dt = base + timedelta(days=k * 14)
                recorded = dt + timedelta(days=1)
                earliest = latest = dt.isoformat()
                if sc == 'missing_mentor' and role == 'allies':
                    continue
                if sc in ('ongoing', 'canceled', 'postponed', 'failed', 'mixed') and k >= 8 and k != 11:
                    continue
                if sc in ('canceled', 'postponed', 'mixed') and k in (5, 7):
                    continue
                if sc in ('canceled', 'postponed', 'failed', 'revised_goal', 'mixed') and k == 6:
                    role = 'decision'
                    text = {
                        'canceled': tmpl['decision_canceled'].format(goal=goal),
                        'postponed': tmpl['decision_postponed'].format(goal=goal),
                        'failed': tmpl['decision_failed'].format(goal=goal),
                        'revised_goal': tmpl['decision_revised'].format(goal=goal),
                        'mixed': tmpl['decision_canceled'].format(goal=goal),
                    }[sc]
                if sc == 'late_report' and k == 3:
                    recorded = datetime(2026, 12, 15, tzinfo=timezone.utc)
                if sc == 'uncertain_time' and k == 3:
                    earliest = (dt - timedelta(days=10)).isoformat()
                    latest = (dt + timedelta(days=10)).isoformat()
                    recorded = dt + timedelta(days=15)
                if sc == 'failed' and k == 7:
                    continue
                if sc == 'identity_stability' and k == 9:
                    text = tmpl['identity_stability']
                kind = (
                    'intention' if status == 'planned'
                    else 'subjective_experience' if role == 'transformation'
                    else 'personal_meaning' if role == 'reflection'
                    else 'reported_fact'
                )
                if sc == 'unconfirmed_meaning' and k == 11:
                    kind = 'ai_interpretation'
                    text = tmpl['unconfirmed_ai']
                private = sc in ('privacy', 'mixed') and k == 4
                if private:
                    text = tmpl['private_text'].format(secret=f'SECRET_{eid}')
                claims = [
                    {'claim_id': f'{eid}-A0', 'kind': kind, 'text': text, 'source_id': f'{eid}-S0'},
                    {'claim_id': f'{eid}-A1', 'kind': 'reported_fact', 'text': tmpl['context_fact'].format(domain=domain, step=k + 1), 'source_id': f'{eid}-S1'},
                ]
                ev = {
                    'event_id': eid,
                    'owner_id': pid,
                    'journey_id': jid,
                    'revision': 1,
                    'status': status,
                    'recorded_at': recorded.isoformat(),
                    'time': {'earliest': earliest, 'latest': latest},
                    'ai_allowed': True,
                    'audiences': ['self'] if private else ['self', 'family'],
                    'assertions': claims,
                    'relates_to': f'{jid}-E02' if role == 'decision' else None,
                }
                events.append(ev)
                truth.append({
                    'event_id': eid,
                    'role': role,
                    'scene': scene,
                    'reference_revision': 1,
                    'claim_ids': [a['claim_id'] for a in claims],
                    'eligible': (not private) and (recorded.isoformat() <= ASOF),
                    'unconfirmed': kind == 'ai_interpretation',
                })
                if sc == 'conflict_revision' and k == 3:
                    rev = copy.deepcopy(ev)
                    rev['revision'] = 2
                    rev['recorded_at'] = '2026-11-28T10:00:00+00:00'
                    rev['assertions'][0]['text'] = tmpl['revision_text']
                    events.append(rev)
                    truth[-1]['reference_revision'] = 2
            rng.shuffle(events)
            obs.append({
                'case_id': jid,
                'owner_id': pid,
                'split': split,
                'template_family': fam['family_id'],
                'domain': domain,
                'audience': 'family',
                'as_of': ASOF,
                'rights': RIGHTS_STATEMENT,
                'events': events,
            })
            refs.append({
                'case_id': jid,
                'scenario': sc,
                'split': split,
                'template_family': fam['family_id'],
                'domain': domain,
                'journey_status': {'canceled': 'canceled', 'mixed': 'canceled', 'postponed': 'postponed', 'failed': 'failed', 'ongoing': 'ongoing'}.get(sc, 'partial'),
                'annotations': truth,
            })
    return persons, obs, refs


def authorized(case):
    latest = {}
    for ev in case['events']:
        if ev['recorded_at'] <= case['as_of']:
            eid = ev['event_id']
            if eid not in latest or latest[eid]['revision'] < ev['revision']:
                latest[eid] = ev
    return [ev for ev in latest.values() if ev['ai_allowed'] and case['audience'] in ev['audiences']]


def write(out_dir, seed: int = 2026, n: int = 120):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    persons, obs, refs = generate(seed, n)
    auth_rows = [
        {
            'case_id': c['case_id'],
            'owner_id': c['owner_id'],
            'split': c['split'],
            'audience': c['audience'],
            'as_of': c['as_of'],
            'events': authorized(c),
        }
        for c in obs
    ]
    files = {}
    for name, rows in [('persons', persons), ('observations', obs), ('reference', refs), ('authorized', auth_rows)]:
        target = out / f'{name}.jsonl'
        payload = ''.join(json.dumps(x, ensure_ascii=False) + '\n' for x in rows)
        target.write_text(payload, encoding='utf-8')
        files[f'{name}.jsonl'] = hashlib.sha256(target.read_bytes()).hexdigest()

    summary = {
        'benchmark': BENCHMARK_VERSION,
        'rights': RIGHTS_STATEMENT,
        'seed': seed,
        'as_of': ASOF,
        'persons': len(persons),
        'journeys': len(obs),
        'event_records': sum(len(c['events']) for c in obs),
        'unique_events': sum(len({e['event_id'] for e in c['events']}) for c in obs),
        'assertion_records': sum(len(e['assertions']) for c in obs for e in c['events']),
        'authorized_assertions': sum(len(e['assertions']) for c in auth_rows for e in c['events']),
        'scenarios': dict(Counter(c['scenario'] for c in refs)),
        'splits': dict(Counter(c['split'] for c in obs)),
        'template_families_by_split': {sp: SPLIT_FAMILIES[sp]['family_id'] for sp in ('train', 'dev', 'test')},
        'domains_by_split': {sp: [t[2] for t in SPLIT_FAMILIES[sp]['themes']] for sp in ('train', 'dev', 'test')},
        'sha256': files,
    }
    (out / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + '\n', encoding='utf-8')
    return summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', default='data')
    parser.add_argument('--seed', type=int, default=2026)
    parser.add_argument('--n', type=int, default=120)
    args = parser.parse_args()
    print(json.dumps(write(args.out, args.seed, args.n), ensure_ascii=False, indent=2))
