"""Production sessions. Only read session metadata, numeric usage and boundaries.

No inference, no automatic assessment. Separates a dispatcher from fresh role
contexts and makes retries, missing coverage and cached inputs visible.
"""
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
from uuid import UUID

from .session_usage import _header, summarize_sessions
from .review_contracts import need

MODULE = Path(__file__).resolve().parents[1]
INDEX = MODULE/'入口核验.json'
# Checkpoints, not billing quotas. Workers may rotate at a saved checkpoint.
LIMITS = {'first':40000, 'root_peak':47000, 'worker_peak':72000,
          'root_calls':45, 'worker_calls':32, 'worker_total':1400000, 'root_total':1200000}
ROLES = {'design','sketch','science','visual','audit','source','cover','canvas','package'}
COUNTERS = ('input_tokens','cached_input_tokens','uncached_input_tokens','output_tokens',
            'total_tokens','noncached_plus_output','responses')


def read(f):
    return json.loads(f.read_text(encoding='utf8'))


def sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def store(path, data):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('x',encoding='utf8') as f:
        json.dump(data,f,ensure_ascii=False,indent=2)


def sessions():
    return Path(os.environ.get('CODEX_HOME',Path.home()/'.codex'))/'sessions'


def current():
    token=os.environ.get('CODEX_THREAD_ID','')
    need(str(UUID(token))==token,'Missing physical thread ID')
    return token


def usage_live(directory, sid):
    """One physical thread only, including all followups. No prompt bodies."""
    need(str(UUID(sid))==sid, 'Invalid thread ID')
    matches=list(directory.rglob('*'+sid+'.jsonl'))
    need(len(matches)==1 and not matches[0].is_symlink(),'Need one real session log for '+sid)
    file=matches[0]
    actual,parent,name=_header(file)
    need(actual==sid,'Session metadata mismatch')
    turns=[];seen={};peak=first=total=0;desktop=False
    cumulative=running_input=initial=largest=updates=0
    with file.open('rb') as f:
        header=json.loads(f.readline())['payload']
        fork=header.get('forked_from_id') or header.get('forked_from_thread_id')
        for raw in f:
            if b'"task_started"' not in raw[:200] and b'"token_usage_record"' not in raw[:180] and b'"token_count"' not in raw[:180]:
                continue
            if not raw.endswith(b'\n'):
                continue
            event=json.loads(raw);row=event['payload']
            if event['type']=='event_msg' and row.get('type')=='task_started':
                turns.append((row.get('turn_id'),row.get('root_turn_id')))
                a=row.get('turn_attribution') or {}
                desktop=(header.get('thread_source')=='agent_created_thread' and
                         a.get('turn_trigger')=='app_tool_create_thread' and not parent and not name and
                         a.get('parent_turn_id')==row.get('root_turn_id') and
                         a.get('root_turn_id')==row.get('root_turn_id') and
                         a.get('turn_id')==row.get('turn_id') and not a.get('initiating_agent_path'))
            if event['type']=='event_msg' and row.get('type')=='token_count' and row.get('info'):
                # Some CLI builds expose only cumulative counters, repeated on refresh.
                counts=row['info']['total_token_usage']
                if counts['total_tokens']!=cumulative:
                    n=counts['input_tokens']-running_input
                    need(n>=0 and counts['total_tokens']>cumulative,'Non-monotone token counts')
                    if not updates:initial=n
                    largest=max(largest,n)
                    running_input=counts['input_tokens']
                    cumulative=counts['total_tokens']
                    updates+=1
            if event['type']!='token_usage_record':
                continue
            need(row['thread_id']==sid,'Usage belongs to another thread')
            counts=row['usage'];ident=row['response_id']
            if ident in seen:
                need(seen[ident]==counts,'Conflicting usage')
                continue
            seen[ident]=counts
            n=counts['input_tokens']
            if len(seen)==1:first=n
            peak=max(peak,n);total+=counts['total_tokens']
    need(turns and all(t and r for t,r in turns),'No live session boundary')
    if not seen and updates:
        first,peak,total=initial,largest,cumulative
    return dict(thread=sid,parent=parent,name=name,fork=bool(fork),turns=turns,desktop=desktop,
                first=first,peak=peak,total=total,calls=len(seen) or updates)


def spawn_mode(directory, parent, role):
    """Do not retain any assignment text. Inspect only dispatch mode and role."""
    if not role:
        return 'unknown'
    need(str(UUID(parent))==parent,'Invalid dispatch thread')
    matches=list(directory.rglob('*'+parent+'.jsonl'))
    if len(matches)!=1 or matches[0].is_symlink():
        return 'unknown'
    with matches[0].open('rb') as stream:
        for raw in stream:
            if b'"spawn_agent"' not in raw or not raw.endswith(b'\n'):
                continue
            item=json.loads(raw).get('payload',{})
            if item.get('type')!='function_call' or item.get('name')!='spawn_agent':
                continue
            args=json.loads(item['arguments'])
            if role.rsplit('/',1)[-1]==args.get('task_name'):
                return args.get('fork_turns','all')
    return 'unknown'


def check_live(info, root=None):
    cold=root is None
    turns=info['turns']
    need(not info['fork'] and not (cold and info['parent']), 'Start a new main thread without history')
    if cold:
        need(len(turns)==1 and (turns[0][0]==turns[0][1] or info.get('desktop') is True),
             'Production needs the first turn of a fresh main thread')
    else:
        need(info['parent']==root['thread'] and all(r==root['turn'] for _,r in turns),
             'Use a fresh direct worker of this production root with no inherited history')
    # An exec can arrive before the first usage event is flushed. The startup
    # call may proceed, while final reporting requires complete actual counters.
    kind='root' if cold else 'worker'
    need(info['first']<=LIMITS['first'],'Inherited or excessive initial context')
    for field in ('calls','peak','total'):
        need(info[field]<=LIMITS[kind+'_'+field], f'{kind} {field} limit. Save the checkpoint and rotate the worker; do not waive reviews')
    return {k:info[k] for k in ('calls','peak','total')}


def verify_engine():
    index=read(INDEX)
    for name,expected in index['files'].items():
        need(sha(MODULE/name)==expected,'Production module changed: '+name)
    return sha(INDEX)


def owner(batch):
    config=read(batch/'batch.json')
    need(config['engine']==verify_engine(),'Finish maintenance before starting production')
    need(current()==config['thread'],'Only the fresh production dispatcher can coordinate')
    live=usage_live(sessions(),current())
    check_live(live)
    need(live['turns'][0]==(config['local_turn'],config['turn']),'Cannot resume production inside a development turn')
    return config


def _register(batch,config,info,role,unit):
    need(role in ROLES and unit in config['items'],'Unknown stage or paper')
    usage=check_live(info,config)
    need(not (batch/'handoffs'/unit/(role+'-'+info['thread']+'.json')).exists(),
         'Rotate to a new worker; the previous worker has handed off')
    record=dict(thread=info['thread'],role=role,unit=unit,root=config['thread'],turn=config['turn'])
    path=batch/'workers'/(info['thread']+'.json')
    if path.exists():
        prev=read(path)
        need(prev['role']==role and prev['root']==config['thread'] and prev['turn']==config['turn'],
             'A physical worker cannot change roles')
        need(role not in ('design','source','canvas') or prev['unit']==unit,'Use a fresh author for each paper')
    else:
        store(path,record)
    receipt=batch/'bindings'/unit/(role+'.json')
    if receipt.exists():
        old=read(receipt)
        need(old==record,'Role already bound. Use a recorded handoff for a replacement.')
    else:
        store(receipt,record)
    return usage


def join(batch,unit,role):
    batch=Path(batch).resolve()
    config=read(batch/'batch.json')
    need(verify_engine()==config['engine'],'Frozen module changed. No development inside production')
    info=usage_live(sessions(),current())
    need(spawn_mode(sessions(),config['thread'],info['name'])!='all',
         'Inherited worker context. Dispatch with fork_turns=none')
    _register(batch,config,info,role,unit)
    return config


def handoff(batch,unit,role,reason):
    cfg=owner(batch)
    need(unit in cfg['items'] and role in ROLES and len(reason.strip())>=10,'Explain the handoff')
    entry=batch/'bindings'/unit/(role+'.json')
    old=read(entry)
    # A handoff preserves all costs and all prior decisions. It does not
    # invalidate a signed review or permit changing reviewer on a blind read.
    need(cfg['mode']=='redraw' and role=='design','Reopen peer review or compact with a new attempt')
    plan=read(batch/'jobs'/unit/'.workflow/plan.json')
    need(any(s['id']=='reflow' and s['status']=='in_progress' for s in plan['steps']),
         'Cannot rotate after the drawing has been sealed')
    history=batch/'handoffs'/unit/(role+'-'+old['thread']+'.json')
    store(history,dict(old,reason=reason))
    entry.unlink()
    return dict(status='pass',renew=role,item=unit)


def start(batch,manifest):
    """Record only real identities, approved sources, constraints and a module pin."""
    live=usage_live(sessions(),current())
    check_live(live)
    spec=read(manifest)
    need(isinstance(spec.get('items'),dict) and spec['items'],'Pass one or more named runs')
    kind=spec.get('mode')
    need(kind in ('redraw','compact'),'Expected redraw or compact')
    cfg=dict(thread=live['thread'],local_turn=live['turns'][0][0],turn=live['turns'][0][1],
             desktop=live['desktop'],engine=verify_engine(),
             mode=kind,manifest=sha(manifest),items={},limits=LIMITS)
    for unit,orig in spec['items'].items():
        need(re.fullmatch('[A-Za-z0-9][A-Za-z0-9_-]{0,47}',unit),'Invalid unit key')
        base=(manifest.parent/orig).resolve()
        src=base/'input/paper.pdf' if kind=='redraw' else base
        pin=dict(origin=str(base),source_sha256=sha(src))
        if kind=='redraw':
            pin.update(plan_sha256=sha(base/'.workflow/plan.json'))
        cfg['items'][unit]=pin
    if kind=='redraw':
        rules=(manifest.parent/spec['snapshot']).resolve()
        cfg.update(snapshot=str(rules),snapshot_sha256=sha(rules))
    batch.mkdir(parents=True,exist_ok=False)
    store(batch/'batch.json',cfg)
    return ready(batch)


def ready(batch):
    cfg=owner(batch)
    def prepare(item):
        key,spec=item;prior=Path(spec['origin']);job=batch/'jobs'/key
        if cfg['mode']=='redraw':
            from .revision import prepare as initialize
            snap=Path(cfg['snapshot'])
            need(sha(snap)==cfg['snapshot_sha256'] and sha(prior/'.workflow/plan.json')==spec['plan_sha256']
                 and sha(prior/'input/paper.pdf')==spec['source_sha256'],'Prior changed')
            if not (job/'.workflow/plan.json').exists():
                initialize(prior,job,snap,'artist-'+key)
            plan=read(job/'.workflow/plan.json')
            state=next((r['id'] for r in plan['steps'] if r['status']!='passed'),'released')
            need(state in ('reflow','patch','release','released'),'Incomplete provenance import')
        else:
            state='source'
            target=job/'input/paper.pdf'
            if not target.exists():
                target.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(prior,target)
            need(sha(target)==spec['source_sha256'],'Source changed')
        return key,state
    with ThreadPoolExecutor(max_workers=3) as pool:
        states=dict(pool.map(prepare,cfg['items'].items()))
    return dict(status='pass',mode=cfg['mode'],jobs=states,limits=LIMITS)


def tally(ledger, bindings):
    groups={}
    for thread,row in ledger['threads'].items():
        role='dispatcher' if thread==ledger['root_thread_id'] else bindings.get(thread,{}).get('role','unbound')
        bucket=groups.setdefault(role,Counter())
        bucket.update({k:row[k] for k in COUNTERS})
    need(sum(x['total_tokens'] for x in groups.values())==ledger['all_logged']['total_tokens'],
         'Role totals do not reconcile')
    return groups


def account(batch, dev_thread=None, dev_turn=None, directory=None):
    cfg=read(batch/'batch.json')
    folder=directory or sessions()
    prod=summarize_sessions(folder,cfg['thread'],cfg['turn'])
    bindings={path.stem:read(path) for path in (batch/'workers').glob('*.json')}
    groups=tally(prod,bindings)
    issues=list(prod['gaps'])
    if cfg.get('desktop'):
        info=usage_live(folder,cfg['thread'])
        if not info['desktop'] or info['turns']!=[(cfg['local_turn'],cfg['turn'])]:
            issues.append('Invalid desktop root pairing')
    if 'unbound' in groups:issues.append('Unregistered worker counted')
    if set(bindings)-set(prod['threads']):issues.append('Missing worker usage')
    if prod['status']!='complete':issues.append('Incomplete production session')
    for sid,v in prod['threads'].items():
        tag='root' if sid==cfg['thread'] else 'worker'
        if tag=='worker':
            mode=spawn_mode(folder, cfg['thread'], v.get('role'))
            if mode!='none':
                issues.append('Worker dispatch not independently verified: '+sid)
        if v['first_input_tokens'] and v['first_input_tokens']>cfg['limits']['first']:
            issues.append('Initial context exceeded: '+sid)
        for name,key in [('peak','peak_input_tokens'),('total','total_tokens'),('calls','responses')]:
            if v.get(key) and v[key]>cfg['limits'][tag+'_'+name]:issues.append(tag+' '+name+' exceeded: '+sid)
    result=dict(status='complete' if not issues else 'partial',flags=issues,roles=groups,production=prod)
    if dev_thread or dev_turn:
        need(dev_thread and dev_turn and dev_thread!=cfg['thread'] and (dev_turn!=cfg['turn'] or cfg.get('desktop') is True),'Use physically separate development and production roots')
        dev=summarize_sessions(folder,dev_thread,dev_turn)
        need(not set(dev['threads'])&set(prod['threads']),'Shared development and production threads')
        result['development']=dev
        if dev['status']!='complete':
            result['status']='partial'
            issues.append('Development snapshot is '+dev['status']+'; production status is separate')
    return result


def add_parser(commands):
    prod=commands.add_parser('production',help='Start a metered cold dispatcher, checkpoint or reconcile a run')
    prod.add_argument('action',choices=['start','resume','account','rotate','patch','check'])
    prod.add_argument('--batch',type=Path,required=True)
    prod.add_argument('--manifest',type=Path)
    prod.add_argument('--out',type=Path)
    for name in ('dev-thread','dev-turn','role','unit','reason'):
        prod.add_argument('--'+name)


def command(args):
    batch=args.batch.resolve()
    if args.action=='start':
        need(args.manifest,'Specify an immutable manifest')
        return start(batch,args.manifest.resolve())
    if args.action=='resume':return ready(batch)
    if args.action=='rotate':return handoff(batch,args.unit,args.role,args.reason or '')
    if args.action=='account':
        need(args.out,'Specify a new local usage report')
        out=account(batch,args.dev_thread,args.dev_turn)
        store(args.out,out)
        return dict(status=out['status'],flags=out['flags'],roles=out['roles'],out=args.out)
    cfg=owner(batch)
    need(not args.unit or args.unit in cfg['items'],'Unknown batch item')
    need(cfg['mode']=='redraw','Use Relay for compact production')
    def step(key):
        from .revision import patch
        job=batch/'jobs'/key
        plan=read(job/'.workflow/plan.json')
        stages={s['id']:s for s in plan['steps']}
        if args.action=='patch' and stages['patch']['status'] not in ('passed','review_pending'):
            for role in ('design','sketch','science','visual'):
                need((batch/'bindings'/key/(role+'.json')).is_file(),'Wait for '+role)
            patch(job)
            plan=read(job/'.workflow/plan.json')
        return key,[(r['id'],r['status']) for r in plan['steps'] if r['status']!='passed']
    with ThreadPoolExecutor(max_workers=3) as pool:
        result=dict(pool.map(step,[args.unit] if args.unit else cfg['items']))
    return dict(status='pass' if args.action=='check' or all(x and x[0]==('patch','review_pending') or not x for x in result.values()) else 'fail',remaining=result)


def binding_record(config_file, unit, required):
    """Bind release to the roles in the approved batch, including the sketch read."""
    config_file=Path(config_file)
    cfg=read(config_file)
    batch=config_file.parent
    need(unit in cfg['items'] and cfg['mode']=='redraw','Unknown production job')
    bindings={}
    for role in required:
        item=read(batch/'bindings'/unit/(role+'.json'))
        worker=item['thread']
        need(str(UUID(worker))==worker and item==dict(thread=worker,role=role,unit=unit,root=cfg['thread'],turn=cfg['turn']),
             'Binding mismatch')
        need(worker not in bindings.values() and worker!=cfg['thread'],'Separate author, dispatcher and reviewers')
        original=read(batch/'workers'/(worker+'.json'))
        need(original['role']==role and original['root']==cfg['thread'] and original['turn']==cfg['turn'],
             'Worker ledger mismatch')
        bindings[role]=worker
    return dict(thread=cfg['thread'],turn=cfg['turn'],workers=bindings,engine=cfg['engine'])


def release_binding(gate):
    pinned=gate.plan.get('authorization',{}).get('batch')
    if not pinned:
        return None
    file=gate.path(pinned).resolve()
    need(file in {gate.path(p['path']).resolve() for p in gate.plan['scope']['protected_inputs']},
         'Pin the production manifest')
    job=gate.base.parent.resolve()
    need(job.parent==file.parent/'jobs','Unexpected batch location')
    rec=binding_record(file,job.name,('design','sketch','science','visual','audit'))
    need(len(gate.publications)==1,'One signed paper per production job')
    pub=next(iter(gate.publications.values()))
    story=read(gate.path(pub['study'])/'story.json')
    need(rec['workers']['sketch']==story['design']['critique']['reader'],'Sketch review belongs to a different worker')
    names={'design':'reflow-self','science':'reflow-paper-reader',
           'visual':'reflow-layout-reader','audit':'patch-paper-auditor'}
    folder=gate.path(pub['preview']).parent
    for role,name in names.items():
        path=folder/(name+'.json')
        need(read(path).get('physical_thread')==rec['workers'][role],
             'Report signed by another worker: '+role)
    return rec
