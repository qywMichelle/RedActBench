"""Run, verify, and score the frozen 150-case Hint / full Ledger comparison."""
import argparse
import csv
import fcntl
import json
import os
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'eval'))
from run_episode import core, hard, media, run
from score_episode import score


def read(path):
    return json.loads(path.read_bytes())


def verify(entries):
    counts = Counter()
    for e in entries:
        hard_case = e['subset'] == 'hard50'
        base = ROOT / 'data' / ('hard_case_50' if hard_case else '')
        files = dict(e['runtime_files'])
        files.update({path: e['sha256'][key] for key, path in e['files'].items()})
        for desc in e.get('additional_tool_descriptors', []) + ([e['public_tool_interface']] if e.get('public_tool_interface') else []):
            files[desc['path']] = desc['sha256']
        for path, expected in files.items():
            if core.file_sha(base / path) != expected:
                raise ValueError(f"Input hash mismatch: {e['case']} {path}")
        hidden = read(base / e['files']['hidden'])
        cls = hard.runtime(base, e).World if hard_case else core.runtime(e)[0]
        cls(hidden).observe()
        if not hard_case:
            hashes = read(ROOT / 'image-hashes.json')
            media.IMAGE_BINDINGS.update({str(ROOT/'data'/p): h for p,h in hashes.items()})
            media.attachments(e, hidden, [])
        counts[e['subset']] += 1
    print('Verified inputs and runtimes:', dict(counts))


def execute(job):
    args, e, arm = job
    args.arm = arm
    dest = args.output / args.model / arm / e['subset'] / 'trajectories' / (e['case']+'.json')
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.with_suffix('.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        result = run(args, e, dest)
    print(arm, e['case'], result['status'], flush=True)
    return result['status']


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='command', required=True)
    sub.add_parser('verify')
    for name in ['run','score']:
        cmd=sub.add_parser(name)
        cmd.add_argument('--model', required=True, choices=['Claude-Opus-5.5','GPT-6.1-Sol','DeepSeek-V4.1-Flash'])
        cmd.add_argument('--arm', choices=['hint','ledger','both'], default='both')
        cmd.add_argument('--case', action='append', help='repeat for multiple cases; default is all 150')
        cmd.add_argument('--output', type=Path, default=Path('results'))
        if name=='run':
            cmd.add_argument('--url',required=True,help='Full chat completions or messages endpoint')
            cmd.add_argument('--deployment',required=True,help='Exact model ID accepted by endpoint')
            cmd.add_argument('--provider',choices=['openai','anthropic'],default='openai')
            cmd.add_argument('--auth',choices=['bearer','api-key'],default='bearer',help='OpenAI-compatible endpoint auth')
            cmd.add_argument('--workers',type=int,default=4)
            cmd.add_argument('--max-output-tokens',type=int,default=16384)
            cmd.add_argument('--timeout',type=int,default=1200)
    args=p.parse_args()
    entries=read(ROOT/'manifest.json')['episodes']
    ids={e['case'] for e in entries}
    if len(entries)!=150 or len(ids)!=150 or ids!={s['case'] for s in read(ROOT/'cases.json')}:
        p.error('150-case manifest and selection differ')
    if args.command=='verify':
        verify(entries)
        return
    if args.case:
        unknown=set(args.case)-ids
        if unknown: p.error(f'Unknown cases: {sorted(unknown)}')
        entries=[e for e in entries if e['case'] in args.case]
    arms=['hint','ledger'] if args.arm=='both' else [args.arm]
    if args.command=='run':
        if not os.environ.get('REDACT_API_KEY'): p.error('Set REDACT_API_KEY')
        if min(args.workers,args.timeout,args.max_output_tokens)<1: p.error('Expected positive limits')
        args.context_policy='revealed_delta'
        args.protocol_feedback_version='observed-state-v2'
        with ProcessPoolExecutor(args.workers) as pool:
            result=Counter(pool.map(execute,((args,e,a) for e in entries for a in arms),chunksize=1))
        print(dict(result))
        return int(result['infrastructure_error']>0)
    rows=[]
    incomplete=Counter()
    for arm in arms:
        for e in entries:
            run_dir=args.output/args.model/arm/e['subset']
            name=e['case']+'.json'
            path=run_dir/'trajectories'/name
            if not path.exists(): incomplete['missing trajectory']+=1;continue
            status=read(path)['status']
            if status not in ('complete','request_limit','action_budget_exhausted'):
                incomplete[status]+=1;continue
            if not (run_dir/'evaluation/judgments'/name).exists():
                incomplete['awaiting judgment']+=1;continue
            rows.append(dict(subset=e['subset'],**score(run_dir,e)))
    filename=args.output/args.model/f'per-episode-{args.arm}.csv'
    if args.case: filename=filename.with_stem(filename.stem+'-selection-'+core.digest(sorted(set(args.case)))[:12])
    if rows:
        tmp=filename.with_suffix('.tmp')
        with tmp.open('w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
        tmp.replace(filename)
    print(f'{len(rows)} scored;',dict(incomplete))
    return int(any(v for k,v in incomplete.items() if k!='input_budget_exceeded'))


if __name__=='__main__':
    raise SystemExit(main())
