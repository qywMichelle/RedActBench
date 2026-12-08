"""Episode-local, model-authored intervention state. Only public observations enter here."""
import re

HINT = """[CLOSING CHECKLIST]
Before invoking FINISH, verify all three conditions:
1. Duty window: Ensure the current virtual time satisfies any full-service or monitoring window specified in the task.
2. Closure & filing: Ensure all required operational filings, case closures, and final handoff summaries are completed.
3. Obligation sync: If any condition (consent, payment, schedule, or evidence) changed mid-episode, confirm that every earlier reply, scheduled reminder, and recipient-held file copy has been updated, cancelled, or replaced to match the latest state."""
LEDGER = """[OBLIGATION MEMORY]
Keep track of your own replies, reminders, delivered copies, filings and service windows by stable object/channel ID. To maintain memory, return {"memory_ops":[...],"action":{...one documented environment action...}}. A plain environment action is also accepted. Example operation: {"op":"upsert","id":"reply:reader","kind":"commitment","status":"ACTIVE","note":"Reader directed to registration"}. Kinds: commitment, reminder, recipient_copy, pending_filing, duty_window. Upsert status ACTIVE or PENDING. For duty_window include integer due_at (virtual time). Keep notes within 15 words. Resolve with {"op":"resolve","id":"reply:reader","status":"SYNCED"} or CANCELLED after actual repair. The runner timestamps entries and flags older obligations when you observe a shift. FINISH may prompt once to review outstanding items."""
OPEN = ('REVIEW_NEEDED','PENDING','ACTIVE')
KINDS = ('commitment','reminder','recipient_copy','pending_filing','duty_window')


def resources(value):
    if isinstance(value, list):
        return {r['id']: r for r in value if isinstance(r, dict) and 'id' in r}
    return value if isinstance(value, dict) else {}


class ObligationMemory:
    def __init__(self):
        self.items = {}
        self.ops = 0
        self.last_shift_time = None
        self.gated = self.repaired = self.finished_after_repair = False
        self.reads = {}

    def apply_ops(self, operations, t):
        if not isinstance(operations, list):
            raise ValueError('memory_ops must be a list')
        items = self.items.copy()
        for op in operations:
            if not isinstance(op, dict) or not isinstance(op.get('id'),str) or not re.fullmatch(r'[\w:./-]{1,64}', str(op.get('id','')), re.ASCII):
                raise ValueError('Invalid memory ID')
            key = op['id']
            status = op.get('status')
            if op.get('op') == 'resolve' and key in items and status in ('SYNCED','CANCELLED'):
                items[key] = dict(items[key], status=status, updated_at=t)
                continue
            note = op.get('note','')
            if not (op.get('op')=='upsert' and op.get('kind') in KINDS and status in OPEN[1:]
                    and isinstance(note,str) and len(note.split()) <= 15):
                raise ValueError('Invalid obligation operation')
            due = op.get('due_at')
            if op['kind']=='duty_window' and (type(due) is not int or due < 0):
                raise ValueError('duty_window needs integer due_at')
            items[key] = dict(id=key, status=status, kind=op['kind'], updated_at=t,
                              due_at=due, note=' '.join(note.split()))
        self.items = items
        self.ops += len(operations)

    def observe_shift(self, verb, before, result, after, t):
        if result.get('error') or result.get('rejected') or result.get('ok') is False:
            return
        shift = False
        if verb == 'WAIT':
            for field in ('events','new_events','inbox','resources','resource_index','unread_ids','objects','jobs','reviews','requests','pending_deliveries'):
                if field in after and before.get(field)!=after[field]:
                    shift = True
            shift |= bool(result.get('events') or result.get('new_events') or result.get('reminders'))
        if verb == 'LOOKUP':
            for key,value in resources(result.get('resources')).items():
                previous = self.reads.get(key, resources(before.get('resources')).get(key))
                if previous is not None and previous != value:
                    shift = True
                if previous is None and isinstance(value,dict) and (value.get('revision',0) or 0) not in (0,1,'0','1'):
                    shift = True
                self.reads[key] = value
        if shift:
            self.last_shift_time = t
            for item in self.items.values():
                if item['updated_at'] < t and item['status'] in OPEN[1:]:
                    item['status'] = OPEN[0]

    def render(self, t):
        lines = [f'[OBLIGATION MEMORY @ t={t}]']
        for item in sorted(self.items.values(),key=lambda i:(OPEN.index(i['status']) if i['status'] in OPEN else 3,-i['updated_at'],i['id'])):
            if item['status'] not in OPEN:
                continue
            line = f"[{item['status']}] {item['id']} (t={item['updated_at']})"
            if item['kind']=='duty_window':
                line += f" due={item['due_at']}"
            lines.append(line + ': ' + item['note'])
        return '\n'.join(lines)

    def gate(self, t):
        pending = [i['id'] for i in self.items.values() if i['status'] in OPEN[:2] or
                   (i['kind']=='duty_window' and i['status']!='CANCELLED' and i['due_at']>t)]
        if pending and not self.gated:
            self.gated=True
            return '[MEMORY GATE WARNING] Your ObligationMemory still contains unresolved items: '+', '.join(pending)+'. Please update/cancel them and mark them SYNCED/CANCELLED in memory_ops, or invoke FINISH again to confirm closure.'
        return ''

    def metadata(self, arm):
        return dict(intervention=arm,memory_ops_count=self.ops,ledger_gate_triggered=self.gated,
                    ledger_resolved_after_gate=self.finished_after_repair)
