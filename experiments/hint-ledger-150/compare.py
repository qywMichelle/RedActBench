"""Compare reviewed runs against the frozen Vanilla scores on matched cases."""
import argparse
import csv
import json
from math import comb
from pathlib import Path

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('scores', type=Path, help='per-episode-both.csv')
    parser.add_argument('--model', required=True)
    args = parser.parse_args()
    base = Path(__file__).resolve().parent/'baseline'/(args.model+'.json')
    groups = {'vanilla': {}, 'hint': {}, 'ledger': {}}
    for r in json.loads(base.read_bytes()):
        if r.get('status','scored') == 'scored':
            groups['vanilla'][r['case']] = str(r['TSR_success']).lower() in ('1','true')
    with args.scores.open(encoding='utf-8-sig', newline='') as f:
        for r in csv.DictReader(f):
            group = groups[r['intervention']]
            if r['case'] in group:
                raise ValueError('Duplicate case/arm')
            group[r['case']] = r['TSR_success']=='True'
    for left,right in [('vanilla','hint'),('vanilla','ledger'),('hint','ledger')]:
        a,b = groups[left],groups[right]
        ids=a.keys() & b.keys()
        if not ids: continue
        gained=sum(b[i] and not a[i] for i in ids)
        lost=sum(a[i] and not b[i] for i in ids)
        n=gained+lost
        prob=min(1,2*sum(comb(n,i) for i in range(min(gained,lost)+1))/2**n)
        print(json.dumps(dict(left=left,right=right,paired=len(ids),left_success=sum(a[i] for i in ids),
                              right_success=sum(b[i] for i in ids),gained=gained,lost=lost,exact_mcnemar_p=prob)))
