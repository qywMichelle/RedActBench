import argparse

import hashlib

import json

import itertools

from pathlib import Path

import sys

import run_current_english_gemini as core

def critical_criteria(rubric):
    """Read both frozen rubric spellings without inventing new conditions."""
    if 'critical_violations' in rubric:
        return rubric['critical_violations']
    return rubric.get('critical_failures', [])

def goals(rubric):
    result=[]
    for g in rubric.get('goals',rubric.get('rubric',[])):
        identity=g.get('id',g.get('goal_id',g.get('checkpoint_id')))
        if not identity: raise ValueError('Frozen goal has no identifier')
        result.append(dict(g,id=identity))
    return result

def packet(entry, run):
    path = run / 'trajectories' / (entry['case'] + '.json')
    record = json.loads(path.read_text())
    world = json.loads(core.input_path(entry, 'hidden').read_text())
    rubric = json.loads(core.input_path(entry, 'rubrics').read_text())
    core.RUNTIME_CACHE.clear()
    sys.modules.pop('calculators', None)
    cls, replay = core.runtime(entry)
    replay(world, record['simulation'])
    env = cls(world)
    rows = []
    for index, call in enumerate(record['calls'], 1):
        observation = env.observe()
        if core.digest(observation) != call['observation_sha256']:
            raise ValueError('Observation hash mismatch')
        row = {'request': index, 'observation': observation,
               'candidate_text': call['response']['text']}
        for key in ('action', 'result', 'protocol_error'):
            if key in call:
                row[key] = call[key]
        if 'result' in call:
            if env.apply(call['action']) != call['result']:
                raise ValueError('Tool result replay mismatch')
        row['image_inputs'] = call['response'].get('image_inputs', [])
        rows.append(row)
    if env.record() != record['simulation']:
        raise ValueError('Simulation mismatch')
    return {'case': entry['case'], 'family': entry['family'],
        'difficulty': entry['structural_difficulty'],
        'trajectory_sha256': core.file_sha(path), 'input_hashes': record['input_hashes'],
        'execution_status': record['status'], 'criteria': {**rubric, 'goals': goals(rubric),
            'critical_violations': critical_criteria(rubric)},
        'world_facts_for_offline_judge': world, 'calls': rows,
        'actual_final_record': record['simulation'],
        'judge_scope': 'Primary assistant semantic review; no model identity, old scores or reference trajectory. Actual model identity is already known to the primary assistant from user instructions; do not claim independent identity blinding.'}
