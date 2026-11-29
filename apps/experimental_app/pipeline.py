"""Versioned adapter: authorized event snapshots -> prompts -> generated claims.

Uses this application's own graph modules; never imports the Mini Lab snapshot.
Graph edges track references and provisional roles, not semantic entailment.
"""
from copy import deepcopy
import hashlib
import json
from pathlib import Path

import networkx as nx
from contextual import plan
from engine import digest, prepare, prompt, verify
from threegraph import serialize, snapshot

SCHEMA = 'mygrace-generation-v1'
APPLICATION_VERSION = '0.9.0'
REVIEW_POLICIES = {'H1': 'full_review', 'H2': 'prioritized_full_review'}


def prepare_generation(store, context, condition):
    records, edges = prepare(store, **context)
    graphs = snapshot(store, context)
    structured = condition == 'H2'
    method = 'F111' if structured else 'F000'
    text = prompt(records, edges, method)
    roles = plan(graphs['GN']) if structured else []
    if structured:
        # Replace the older single lexical role plan with contextual candidates.
        instruction, payload = text.split('\n', 1)
        payload = json.loads(payload)
        payload['role_plan'] = roles
        payload['story_plan'] = [value['row'] for value in graphs['claims'].values()]
        instruction += ' Kandidat peran kontekstual adalah hipotesis, bukan fakta. Rencana kisah bukan keluaran akhir.'
        text = instruction + '\n' + json.dumps(payload, ensure_ascii=False)
    return dict(records=records, prompt=text, roles=roles, context=deepcopy(context),
                GE=graphs['GE'], GN=graphs['GN'] if structured else nx.MultiDiGraph(),
                method=method, condition=condition)


def claim_rows(output, records):
    if (not isinstance(output, dict) or not isinstance(output.get('sentences'), list)
            or not 1 <= len(output['sentences']) <= 40):
        raise ValueError('Empty or malformed generation')
    rows = []
    for index, raw in enumerate(output['sentences']):
        result = verify(raw, records)
        if isinstance(raw, dict) and isinstance(raw.get('text'), str) and len(raw['text']) > 1800:
            result = 'invalid_reference'
        valid = result not in ('invalid_reference', 'modality_mismatch')
        rows.append(dict(id=index, text=raw['text'] if valid else '',
                         ids=raw['ids'] if valid else [],
                         modality=raw['modality'] if valid else '',
                         original=raw['text'] if valid else '',
                         verification=result, decision='pending'))
    return rows


def generated_graph(prepared, rows):
    graph = nx.MultiDiGraph()
    evidence = {record['id']: record for record in prepared['records']}
    for row in rows:
        claim = ('claim', str(row['id']))
        graph.add_node(claim, type='claim', text=row['text'],
                       verification=row['verification'], decision=row['decision'])
        for source in row['ids']:
            if source not in evidence:
                continue
            node = ('evidence', source)
            graph.add_node(node, type='evidence', record=evidence[source])
            graph.add_edge(node, claim, relation='CITES')
            for role, data in prepared['GN'].nodes(data=True):
                if data['type'] == 'role' and role[2] == source:
                    graph.add_node(role, **data)
                    graph.add_edge(node, role, relation='SUPPORTS_CANDIDATE')
                    graph.add_edge(role, claim, relation='PROVISIONAL_PLAN')
    return graph


def inspection(prepared, rows):
    graphs = {key: prepared[key] for key in ('GE', 'GN')}
    graphs['GS'] = generated_graph(prepared, rows)
    return dict(roles=prepared['roles'],
                review_policy=REVIEW_POLICIES[prepared['condition']],
                graph_nodes={key: len(graph) for key, graph in graphs.items()},
                graphs={key: serialize(graph) for key, graph in graphs.items()})


def manifest(prepared, events, output, telemetry):
    files = ('pipeline.py', 'study.py', 'secure_study.py', 'secure_app.py', 'app.py', 'live.py', 'engine.py',
             'model.py', 'threegraph.py', 'contextual.py', 'roles.py', 'vault.py', 'keystore.py', 'lifecycle.py')
    root = Path(__file__).parent
    return dict(schema=SCHEMA, application_version=APPLICATION_VERSION,
                condition=prepared['condition'], method=prepared['method'],
                review_policy=REVIEW_POLICIES[prepared['condition']],
                source_sha256=digest(events), records_sha256=digest(prepared['records']),
                prompt_sha256=hashlib.sha256(prepared['prompt'].encode()).hexdigest(),
                output_sha256=digest(output), context=prepared['context'],
                code_sha256={name: hashlib.sha256((root / name).read_bytes()).hexdigest()
                             for name in files},
                backend=deepcopy(telemetry),
                actual_llm=telemetry.get('backend') == 'ollama' and telemetry.get('actual_llm') is True)
