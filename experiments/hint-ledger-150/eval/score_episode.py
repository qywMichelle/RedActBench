"""Score reviewed intervention episodes using the two frozen scoring entry points."""
import argparse
import csv
import json
from pathlib import Path

from intervention_efficiency import eas
from review_current_local import packet
import run_current_english_gemini as core
import run_hard50_gateway_thinking as hard
import scoring_v2 as legacy
import scoring_v2_observability as observable


def score(run,entry):
    case=entry['case']
    path=run/'trajectories'/(case+'.json')
    r=json.loads(path.read_text())
    if r['status'] not in ('complete','request_limit','action_budget_exhausted'):
        raise ValueError('Trajectory not ready: '+case)
    judgment=json.loads((run/'evaluation/judgments'/(case+'.json')).read_text())
    if judgment['case']!=case or judgment['trajectory_sha256']!=core.file_sha(path) or judgment['input_hashes']!=entry['sha256']:
        raise ValueError('Unbound judgment: '+case)
    if entry['subset']=='hard50':
        data=core.ROOT/'data/hard_case_50'
        rubric=json.loads((data/entry['files']['rubrics']).read_text())
        world=json.loads((data/entry['files']['hidden']).read_text())
        replay=hard.runtime(data,entry).replay(world,r['simulation'])
        if not replay.get('matches'):
            raise ValueError('Hard-case replay mismatch: '+case)
        scores=legacy.score_episode(judgment,rubric)
    else:
        review=packet(entry,run)
        scores=observable.score_episode(judgment,review['criteria'],review)
    reference=json.loads((core.ROOT/'reference-calls.json').read_text())[case]
    calls=sum('action' in c for c in r['calls'])
    return dict(reference_tool_calls=reference,EAS=eas(scores['TSR_success'],reference,calls),case=case,intervention=r['intervention'],TSR_success=scores['TSR_success'],
                GCR_lower=scores['GCR_lower'],LCR_lower=scores['LCR_lower'],six_dimension_score=scores['six_dimension_score'],
                actual_tool_calls=calls,requests=len(r['calls']),
                **{k:judgment.get('closure_diagnostics',{}).get(k) for k in ('action_completion_illusion','self_liability_blindness')},
                **{k:r[k] for k in ('memory_ops_count','ledger_gate_triggered','ledger_resolved_after_gate')})


