"""Run one intervention episode using the frozen public prompt and simulator."""
import argparse
import base64
import fcntl
import json
import os
from pathlib import Path
import requests

import run_current_local_multimodal as media
import run_hard50_gateway_thinking as hard
from obligation_memory import HINT, LEDGER, ObligationMemory

core = media.core
ROOT = core.ROOT
from transport import request_body, send


def ledger_instruction(challenge):
    field = 'op' if challenge else 'action'
    example = json.dumps({field: 'READ', 'ids': ['<visible resource id>'], 'memory_ops': []})
    memory = LEDGER[LEDGER.index('Example operation:'):]
    return ("[OBLIGATION MEMORY] Keep a ledger of your replies, reminders, recipient copies, filings and service windows. "
            "Return the same single environment action as usual. Add optional memory_ops beside its existing fields. "
            f"The top-level {field!r} is a string. Example format: {example}. "
            "Use the verb and arguments in the current tool protocol. "+memory)


def decode(text, ledger, parse_action):
    if ledger:
        try:
            obj = json.loads(text)
        except ValueError:
            obj = None
        if isinstance(obj,dict) and ('memory_ops' in obj or isinstance(obj.get('action'),dict)):
            action = obj['action'] if isinstance(obj.get('action'),dict) else {k:v for k,v in obj.items() if k!='memory_ops'}
            try:
                return parse_action(json.dumps(action)), obj.get('memory_ops',[])
            except ValueError as exc:
                field = 'op' if parse_action is hard.parse_action else 'action'
                raise ValueError(f'Expected a flat environment action with a string field "{field}". Put memory_ops alongside that field; copy the documented arguments.') from exc
    action = parse_action(text)
    if 'memory_ops' in action:
        raise ValueError('memory_ops requires the ledger protocol')
    return action, []


def run(args, entry, destination):
    challenge = entry['subset']=='hard50'
    data = ROOT/'data' / ('hard_case_50' if challenge else '')
    for field, name in entry['files'].items():
        if core.file_sha(data/name)!=entry['sha256'][field]:
            raise ValueError(f'Frozen input mismatch: {name}')
    for name, expected in entry['runtime_files'].items():
        if core.file_sha(data/name)!=expected:
            raise ValueError(f'Frozen runtime mismatch: {name}')
    hidden=json.loads((data/entry['files']['hidden']).read_text())
    if challenge:
        module=hard.runtime(data,entry)
        world=module.World(hidden)
        descriptors=hard.public_descriptors(data,entry)
    else:
        world=core.runtime(entry)[0](hidden)
    if not challenge:
        images = json.loads((ROOT/'image-hashes.json').read_text())
        media.IMAGE_BINDINGS.update({str(ROOT/'data'/p): h for p,h in images.items()})
    state=ObligationMemory()
    history=[]
    error=''
    ledger=args.arm=='ledger'
    config=dict(protocol_version='flat-ledger-full-v1',case=entry['case'],model=args.model,intervention=args.arm,provider=args.provider, deployment=args.deployment, max_output_tokens=args.max_output_tokens, endpoint_sha256=core.digest(args.url),
                input_hashes=entry['sha256'],runtime_files=entry['runtime_files'],
                implementation={p.name:core.file_sha(p) for p in (Path(__file__),Path(__file__).with_name('obligation_memory.py'),Path(__file__).with_name('transport.py'))})
    record=dict(**config,episode_id=entry['episode_id'],calls=[],status='running')
    if destination.exists():
        record=json.loads(destination.read_text())
        if any(record.get(k)!=v for k,v in config.items()):
            raise ValueError('Checkpoint configuration differs')
        if record['status'] in ('complete','request_limit','action_budget_exhausted','input_budget_exceeded'):
            return record
    saved=list(record['calls'])
    record['calls']=[]
    session=requests.Session()
    session.trust_env=False
    for index in range(201):
        obs=world.observe()
        t=obs.get('time',obs.get('clock'))
        if world.done or index==200 or obs.get('budget',{}).get('remaining',1)==0:
            record['status']='complete' if world.done else ('request_limit' if index==200 else 'action_budget_exhausted')
            break
        prompt=hard.prompt(obs,history,descriptors) if challenge else core.build_prompt(args,obs,error,history)
        if args.arm=='hint':
            prompt+='\n'+HINT
        if ledger:
            marker='CURRENT PUBLIC WORLD OBSERVATION:\n' if challenge else 'CURRENT OBSERVATION:\n'
            start=prompt.rindex(marker)+len(marker)
            prompt=prompt[:start]+state.render(t)+'\n'+prompt[start:]+'\n'+ledger_instruction(challenge)
        if len(prompt)>200000:
            record['status']='input_budget_exceeded'
            break
        image_refs=[] if challenge else media.attachments(entry,obs,history)
        content=[{'type':'text','text':prompt}]
        for ref,image in image_refs:
            content.extend([{'type':'text','text':'Original revealed evidence image: '+json.dumps(ref)},
                            {'type':'image_url','image_url':{'url':'data:image/png;base64,'+base64.b64encode(image).decode()}}])
        body=request_body(args, prompt if challenge else content)
        binding=core.digest(body)
        if index<len(saved):
            response=saved[index]['response']
            if response['request_body_sha256']!=binding:
                raise ValueError('Checkpoint prompt replay differs')
        else:
            try:
                text, usage, finish = send(session,args,body)
                response=dict(text=text,usage=usage,finish_reason=finish,request_body_sha256=binding,image_inputs=[ref for ref,_ in image_refs])
            except (requests.RequestException,ValueError,KeyError,IndexError) as exc:
                record.update(status='infrastructure_error',error=(f'HTTP {exc.response.status_code}' if isinstance(exc, requests.HTTPError) else type(exc).__name__))
                break
        row=dict(request_index=index+1,observation_sha256=core.digest(obs),time_before=t,response=response)
        error=''
        try:
            action,ops=decode(response['text'],ledger,hard.parse_action if challenge else core.parse)
            verb=action.get('op',action.get('action','')).upper()
            if ledger:
                state.apply_ops(ops,t)
                row['memory_ops']=ops
            warning=state.gate(t) if ledger and verb=='FINISH' else ''
            if warning:
                row['gate_warning']=warning
                error=warning
            else:
                row['action']=action
                result=world.apply(action)
                row['result']=result
                after=world.observe()
                now=after.get('time',after.get('clock'))
                if result.get('error') or result.get('ok') is False or result.get('rejected'):
                    error=str(result.get('error','Rejected'))
                    row['protocol_error']=error
                elif ledger:
                    state.observe_shift(verb,obs,result,after,now)
                    if state.gated:
                        if verb=='WAIT':
                            state.repaired |= any(i['kind']=='duty_window' and t<i['due_at']<=now for i in state.items.values())
                        elif verb in ('WRITE','SET','REPLY','ASK','OPERATE','COMMIT','SEND','UPDATE','CANCEL','REPLACE','PUBLISH','FILE','SUBMIT','DELIVER'):
                            state.repaired |= result.get('applied') is not False
                    if verb=='FINISH' and world.done:
                        state.finished_after_repair=state.repaired
        except (ValueError,TypeError,KeyError) as exc:
            error=str(exc)[:500]
            row['protocol_error']=error
        if challenge:
            history.append(dict(turn=index+1,assistant=response['text'],**{k:row[k] for k in ('result','protocol_error','gate_warning') if k in row}))
        else:
            interaction=core.interaction(obs,row)
            if 'gate_warning' in row:
                interaction['protocol_error']=row['gate_warning']
            history.append(interaction)
        if index<len(saved) and saved[index]!=row:
            raise ValueError('Checkpoint action replay differs')
        record['calls'].append(row)
        if index>=len(saved):
            record.update(simulation=world.record(),status='running',**state.metadata(args.arm))
            record.pop('error',None)
            core.write(destination,record)
    record.update(simulation=world.record(),ledger_items=list(state.items.values()),last_shift_time=state.last_shift_time,
                  protocol_error_count=sum('protocol_error' in c for c in record['calls']),**state.metadata(args.arm))
    core.write(destination,record)
    return record


