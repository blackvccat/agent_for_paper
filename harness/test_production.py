"""Cold-start and accounting checks with synthetic, non-billable usage metadata."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from harness import production as p


class Cold(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d=Path(t.name)
        self.root=str(uuid4())
        self.cfg=dict(thread=self.root,turn='trial',items={'a':{},'b':{}},mode='redraw',engine='pin')
        p.store(self.d/'batch.json',self.cfg)
        self.info=dict(thread=self.root,parent=None,fork=False,turns=[('trial','trial')],
                       first=25000,peak=28000,total=25000,calls=1)

    def child(self):
        return dict(self.info,parent=self.root,thread=str(uuid4()),turns=[('child','trial')])

    def test_first_turn_only(self):
        p.check_live(self.info)
        for diff in [dict(fork=True),dict(first=41000),dict(parent='not-root'),
                     dict(turns=[('old','old'),('now','now')]),dict(calls=60),dict(peak=99000),dict(total=1300000)]:
            self.assertRaises(ValueError,p.check_live,dict(self.info,**diff))
        for diff in [dict(parent='dev'),dict(turns=[('worker','dev')]),dict(peak=82000),dict(calls=34)]:
            self.assertRaises(ValueError,p.check_live,dict(self.child(),**diff),self.cfg)

    def test_dispatch_without_history(self):
        f=self.d/(self.root+'.jsonl')
        def msg(name,**extra):
            return json.dumps(dict(type='response_item',payload=dict(type='function_call',name='spawn_agent',
                   arguments=json.dumps(dict(task_name=name,message='x'*2200,**extra)))))+'\n'
        f.write_text(msg('cold',fork_turns='none')+msg('inherited'))
        self.assertEqual(p.spawn_mode(self.d,self.root,'/root/cold'),'none')
        self.assertEqual(p.spawn_mode(self.d,self.root,'/root/inherited'),'all')
        self.assertEqual(p.spawn_mode(self.d,self.root,'/root/other'),'unknown')

    def test_desktop_dispatch_uses_distinct_physical_root(self):
        f=self.d/(self.root+'.jsonl')
        header=dict(type='session_meta',payload=dict(id=self.root,source='vscode',
                    thread_source='agent_created_thread'))
        a=dict(turn_trigger='app_tool_create_thread',turn_id='b',root_turn_id='a',parent_turn_id='a')
        start=dict(type='event_msg',payload=dict(type='task_started',turn_id='b',root_turn_id='a',turn_attribution=a))
        def validate():
            f.write_text(''.join(json.dumps(v)+'\n' for v in (header,start)))
            p.check_live(p.usage_live(self.d,self.root))
        validate()
        for field in ('turn_trigger','parent_turn_id','turn_id','root_turn_id','initiating_agent_path'):
            old=a.get(field)
            a[field]='bad'
            self.assertRaises(ValueError,validate)
            a[field]=old
        header['payload']['parent_thread_id']='a'
        self.assertRaises(ValueError,validate)

    def test_live_file(self):
        header=dict(type='session_meta',payload=dict(id=self.root,source='cli'))
        start=dict(type='event_msg',payload=dict(type='task_started',turn_id='x',root_turn_id='x'))
        usage=dict(type='token_usage_record',payload=dict(thread_id=self.root,response_id='response',
                   usage=dict(input_tokens=1024,total_tokens=1300,cached_input_tokens=1000)))
        f=self.d/(self.root+'.jsonl')
        f.write_text(''.join(json.dumps(v)+'\n' for v in (header,start,usage,usage)))
        r=p.usage_live(self.d,self.root)
        self.assertEqual((r['calls'],r['peak'],r['total']),(1,1024,1300))
        p.check_live(r)
        f.write_text(f.read_text()+json.dumps(start)+'\n')
        self.assertRaises(ValueError,p.check_live,p.usage_live(self.d,self.root))

    def test_role_and_paper_separation(self):
        worker=self.child()
        p._register(self.d,self.cfg,worker,'design','a')
        for role,unit in [('design','b'),('science','a')]:
            self.assertRaises(ValueError,p._register,self.d,self.cfg,worker,role,unit)
        self.assertRaises(ValueError,p._register,self.d,self.cfg,self.child(),'design','a')
        self.assertRaises(FileNotFoundError,p.binding_record,self.d/'batch.json','a',('design','science'))
        other=self.child()
        for unit in ('a','b'):
            p._register(self.d,self.cfg,other,'science',unit)
        r=p.binding_record(self.d/'batch.json','a',('design','science'))
        self.assertEqual(len(set(r['workers'].values())),2)

    def test_retired_role_cannot_return(self):
        worker=self.child()
        p.store(self.d/'handoffs'/'a'/('design-'+worker['thread']+'.json'),{})
        self.assertRaises(ValueError,p._register,self.d,self.cfg,worker,'design','a')

    def test_dev_gap_reported_separately(self):
        a={k:500 for k in p.COUNTERS}
        a.update(first_input_tokens=100,peak_input_tokens=150,responses=2)
        prod=dict(root_thread_id=self.root,threads={self.root:a},all_logged={'total_tokens':500},gaps=[],status='complete')
        cfg=dict(self.cfg,limits=p.LIMITS)
        with patch.object(p,'read',return_value=cfg),patch.object(p,'summarize_sessions',
            side_effect=[prod,dict(threads={},status='unavailable')]):
            report=p.account(self.d,'dev','turn')
            self.assertEqual(report['status'],'partial')
            self.assertEqual(report['production']['status'],'complete')

    def test_charges_for_unbound_and_mixed_work(self):
        a={k:500 for k in p.COUNTERS}
        a.update(first_input_tokens=100,peak_input_tokens=150,responses=2)
        fake=dict(root_thread_id=self.root,threads={self.root:a,'unregistered':a},
                  all_logged={'total_tokens':1000},gaps=[],status='complete')
        cfg=dict(self.cfg,limits=p.LIMITS)
        with patch.object(p,'read',return_value=cfg),patch.object(p,'summarize_sessions',return_value=fake):
            report=p.account(self.d)
            self.assertEqual(report['status'],'partial')
            self.assertEqual(report['roles']['unbound']['total_tokens'],500)
            self.assertRaises(ValueError,p.account,self.d,self.root,'dev')
            self.assertRaises(ValueError,p.account,self.d,'separate','dev')


if __name__=='__main__':unittest.main()
