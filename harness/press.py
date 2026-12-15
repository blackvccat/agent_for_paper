"""A compact, file-based interface to the existing free native design tools.

Every visual choice, tradeoff, assessment and verdict comes from a person or
an independent author/reader. The harness binds inputs and replays outputs.
"""
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as Args

from . import communication, divergence, lettering, method_reading
from .concept_batch import group, label, svg
from .production import read, sha, store, current, join
from .review_contracts import need


def validate_critique(rows,preference,n):
    letters='ABCD'[:n]
    need(len(rows)==n and preference in [*letters,'none'],'Read every draft with an optional veto')
    result=[]
    for key,(verdict,first,relation,risk) in zip(letters,rows):
        need(verdict in ('keep','reject') and (preference!=key or verdict=='keep'),'Invalid vote')
        row=dict(first_read=first,without_labels=relation,risk=risk)
        communication.concrete(row,tuple(row))
        result.append(dict(row,id=key,verdict=verdict))
    return result


def concept_set(ideas,sketches,claim_ids,source_hash):
    need(6<=len(ideas)<=10 and 3<=len(sketches)<=4,'Explore 6–10 ideas and draw 3–4')
    rows=[]
    for index,(question,entry,relation,risk,reason) in enumerate(ideas):
        row=dict(id='idea'+str(index+1),question=question,entry=entry,visual_relation=relation,
                 risk=risk,shortlist_reason=reason,focus=claim_ids)
        if index<len(sketches):
            key,_=sketches[index]
            need(key in claim_ids,'Sketch focus must be a real claim')
            row.update(focus=[key],marks={key:'witness'},sketch=f'{index+1}.svg')
        rows.append(row)
    return dict(version=1,source_sha256=source_hash,claim_ids=claim_ids,concepts=rows)


def evidence(files):
    """Use the cited original prose, not an old solution or a ranker."""
    story=read(files/'story.json')
    blocks=read(files/'reading.json')['blocks']
    return [(a['block'],a['quote']) for a in story['evidence']
            if method_reading.clean(a['quote']) in blocks[a['block']]['text']]


class Job:
    def __init__(self,batch,key,role):
        self.batch=Path(batch).resolve()
        self.key=key
        self.role=role
        config=join(self.batch,key,role)
        need(config['mode']=='redraw','Use Relay for a first-time compact job')
        self.run=self.batch/'jobs'/key
        self.src=self.run/'input/paper.pdf'
        self.base=self.run/'scratch/layout'
        self.native=self.base/'native'
        self.prior=Path(config['items'][key]['origin'])/'scratch/layout'
        self.folder=self.batch/'work'/key
        self.folder.mkdir(exist_ok=True,parents=True)
        self.board_dir=self.folder/'board'

    def require(self,*roles):
        need(self.role in roles,'Wrong role for this operation')
        join(self.batch,self.key,self.role)

    def studio_view(self):
        self.require('science','visual')
        need(self.blind_file.is_file(),'Save the blind observations first')
        from .studio import view
        return view(self.native/'proof/method.svg',self.folder/('view-'+self.role))

    @property
    def reading_file(self):
        return self.folder/(self.role+'-first-route.json')

    def read_trace(self,entry,change,result,possible_misread,*,recall=None):
        """Freeze the colour reading before consulting the source or author map."""
        self.require('science','visual')
        need(self.blind_file.is_file(),'Complete blind and ablation first')
        row=dict(entry=entry,change=change,result=result,possible_misread=possible_misread)
        communication.concrete(row,tuple(row))
        if recall is not None:
            from . import narrative
            narrative.recall(recall)
            row['first']=dict(reader=self._pub()['readers'][self.role],recall=recall,
                              picture_sha256=narrative.fingerprint((self.native/'proof/method.svg').read_text()))
        store(self.reading_file,dict(row,art_sha256=sha(self.native/'proof/method.svg')))

    def brief(self):
        self.require('design','science','visual','audit')
        if self.role in ('science','visual'):
            need(self.blind_file.is_file(),'Save both blind observations before opening source')
            if 'purpose' in read(self.native/'intent.json'):
                need(self.reading_file.is_file(),'Record the visible route before opening source')
            if read(self.native/'intent.json').get('flow',{}).get('narrative'):
                need('first' in read(self.reading_file),'Save the unaided reading before opening the paper')
        data=self.prior/'native'
        meta=read(data/'proof/lettering.json')
        lines=evidence(data)
        story=read(data/'story.json')
        need(len(lines)==len(story['evidence']),'Stale source passages')
        return dict(paper=str(self.src),size=[meta['width_pt'],meta['height_pt']],
                    caption=read(self.prior/'layout.json')['caption_text'],
                    text=lines,claims={r['id']:[r['change'],r['condition'],r['cannot_infer']] for r in story['claims']})

    def _art(self,parts):
        info=read(self.prior/'native/proof/lettering.json')
        w,h=info['width_pt'],info['height_pt']
        need(isinstance(parts,str) and '<svg' not in parts,'Use native fragments in paper coordinates')
        return svg(w,h,parts)

    def board(self,ideas,sketches):
        self.require('design')
        source=read(self.prior/'native/story.json')
        deck=concept_set(ideas,sketches,[c['id'] for c in source['claims']],sha(self.src))
        need(not self.board_dir.exists(),'Keep the reviewed board unchanged')
        with TemporaryDirectory(dir=self.folder) as tmp:
            draft=Path(tmp)
            store(draft/'ideas.json',deck)
            for index,(_,parts) in enumerate(sketches):
                (draft/f'{index+1}.svg').write_text(self._art(parts),encoding='utf8')
            divergence.sketch(Args(concepts=draft/'ideas.json',out_dir=self.board_dir))
        return self.board_dir/'board.png'

    def judge(self,preference,rows):
        self.require('sketch')
        template=read(self.board_dir/'critique.template.json')
        n=len(template['observations'])
        need(sha(self.board_dir/'board.png')==template['board_sha256'],'Read the current board')
        observations=validate_critique(rows,preference,n)
        store(self.folder/'critique.json',dict(template,reader=current(),observations=observations,
                                              preference=preference))
        return preference

    def render(self,choice,parts,ink,trades,reason,correction,intent,size=None,*,hierarchy=False,flow=None,purpose="method"):
        """Create a new unsealed proof. No mutation of a decision under review."""
        self.require('design')
        source=self.prior/'native'
        story=read(source/'story.json')
        deck=read(self.board_dir/'deck.json')
        critic=read(self.folder/'critique.json')
        need(critic['reader']!=current(),'Independent critique required')
        need(critic['preference']!='none','All drawings vetoed. Redesign and re-review.')
        drafts=deck['drafts']
        need(choice in list('ABCD'[:len(drafts)]) and len(trades)==len(drafts),'Compare each sketch')
        chosen=drafts['ABCD'.index(choice)]
        concept=chosen['id']
        primary=next(iter(chosen['marks']))
        need(set(ink)=={c['id'] for c in story['claims']},'Account for each claim')
        for c in story['claims']:
            values=ink[c['id']]
            c['ink_ids']=values.split() if isinstance(values,str) else values
        decision=dict(author='artist-'+self.key,deck_sha256=deck['deck_sha256'],primary=concept,
                      reason=reason,correction=correction,tradeoffs=[dict(id=d['id'],gain=g,cost=l)
                      for d,(g,l) in zip(drafts,trades)],transfers=[
                      {'from':concept,'claim':primary,'to':'witness','why':reason}])
        # Do not use historical geometry, the prior selection or its evaluation.
        for key in ('design','alternatives','selection_reason','selected','version'):
            story.pop(key,None)
        figure_kind=purpose
        obj,relation,counter,omissions,selection=intent
        purpose=dict(object=obj,relation=relation,counterfactual=counter,omission=omissions,
                     choice=selection,focus='witness',graph=read(source/'intent.json')['graph'])
        purpose['purpose']=figure_kind
        if flow is not None:purpose['flow']=flow
        communication.concrete(purpose,('object','relation','counterfactual','omission','choice'))
        with TemporaryDirectory(dir=self.folder) as directory:
            tmp=Path(directory)
            out=tmp/'candidate'
            store(out/'intent.json',purpose)
            store(tmp/'evidence.json',story)
            store(tmp/'decision.json',decision)
            divergence.select(Args(story=tmp/'evidence.json',deck=self.board_dir/'deck.json',
                               critique=self.folder/'critique.json',decision=tmp/'decision.json',
                               out=out/'story.json'))
            shutil.copyfile(source/'reading.json',out/'reading.json')
            meta=read(source/'proof/lettering.json')
            raw=self._art(parts)
            if flow is not None:
                from .flow import route
                raw=route(raw,flow)
            (tmp/'in.svg').write_text(raw,encoding='utf8')
            text=tmp/'lettering'
            lettering.run(Args(svg=tmp/'in.svg',source=self.src,width_pt=meta['width_pt'],
                        minimum_pt=meta['minimum_pt'],label_pt=size or meta['label_pt'],
                        out_dir=text,family=meta['family'],hierarchy=hierarchy))
            method_reading.compile_study(Args(reading=out/'reading.json',source=self.src,story=out/'story.json',
                      svg=text/'method.svg',lettering=text/'lettering.json',backend='mupdf',
                      out_dir=out/'proof',summary=True))
            pub=self._pub()
            from .flow import audit,check_tiers
            if flow is not None:
                check_tiers((out/'proof/editable.svg').read_text())
            mechanism=read(self.run/'.workflow'/pub['graph'])
            proof=(out/'proof/method.svg').read_text()
            audit(purpose,mechanism,proof)
            from .narrative import gate_check
            gate_check(purpose,mechanism,proof)
            communication.probe(Args(svg=out/'proof/method.svg',focus=['witness'],
                before=self.run/'.workflow'/pub['prior'],out_dir=out/'ink'))
            _,metrics=communication.probes((out/'proof/method.svg').read_text(),['witness'],
                                          (source/'proof/method.svg').read_text())
            need(metrics['shape_distance']>.02,'Prior geometry repeated')
            store(out/'author.json',dict(worker=current(),critic=critic['reader'],
                   decision=choice,proof=sha(out/'proof/figure.pdf')))
            final=self.folder/('candidate-'+sha(out/'story.json')[:8]+'-'+sha(out/'proof/method.svg')[:10])
            if not final.exists():
                out.rename(final)
            return final

    def _pub(self):
        plan=read(self.run/'.workflow/plan.json')
        return next(r['publications'][0] for r in plan['steps'] if r['id']=='reflow')

    def seal(self,candidate,notes):
        self.require('design')
        from .revision import seal
        candidate=Path(candidate).resolve()
        need(candidate.parent==self.folder and candidate.name.startswith('candidate-'),
             'Choose a rendered candidate from this job')
        author=read(candidate/'author.json')
        need(author['worker']==current() and author['proof']==sha(candidate/'proof/figure.pdf'),
             'Inspect the actual candidate before sealing')
        need(set(notes)=={'evidence','caption','legibility','flow'},'Author observations required')
        communication.concrete(notes,tuple(notes))
        if not self.native.exists() or not any(self.native.iterdir()):
            shutil.copytree(candidate,self.native,dirs_exist_ok=True,ignore=shutil.ignore_patterns('author.json'))
        need(sha(self.native/'proof/figure.pdf')==author['proof'],'Reopen before replacing sealed files')
        seal(self.run,notes)
        return self.key

    @property
    def blind_file(self):
        return self.base/(self.role+'-blind.json')

    def blind(self,first,lost,survives):
        self.require('science','visual')
        ink=self.native/'ink'
        row=dict(first_read=first,lost_relation=lost,surviving_relation=survives)
        communication.concrete(row,tuple(row))
        store(self.blind_file,dict(row,blind_sha256=sha(ink/'blind.png'),
                                   witness_sha256=sha(ink/'without-witness.png')))

    def review(self,decision,claims,alternative,objection,resolution,field_notes,page_notes,*,studio=None,trace=None):
        self.require('science','visual')
        from .revision import submit
        need(decision=='pass','Decline and send defects to the coordinator. No release.')
        need(len(field_notes)==3 and len(page_notes)==3,'Complete role and page observations')
        row=read(self.blind_file)
        role=self.role
        fields=communication.SCI if role=='science' else communication.ART
        row.update(zip(fields,field_notes))
        row.update(zip(('discussion','format','placement_risk'),page_notes))
        row.update(role=role,reader=self._pub()['readers'][role],focus='witness',verdict=decision,
                   alternative=alternative,objection=objection,resolution=resolution,**self._approval,
                   preview_sha256=sha(self.base/'preview.pdf'),
                   claims={k:dict(visible=v,risk=r) for k,(v,r) in claims.items()})
        if trace is not None:
            first=read(self.reading_file)
            need(not set(first).intersection(trace),'Do not rewrite first impressions')
            row['trace']=dict(first,**trace)
        if studio is not None:
            row["studio"]=studio
        submit(self.run,role,row)
        return self.key

    def approve(self,*,prefer,label_dependency,unresolved):
        """All three judgements are required explicitly before a positive review."""
        self.require('science','visual')
        self._approval=dict(prefer=prefer,label_dependency=label_dependency,unresolved=unresolved)
        return self

    def finish(self,decision,placement,continuity,references):
        self.require('audit')
        from .revision import finish
        need(decision=='pass','Independent verification pending or failed')
        notes=dict(placement=placement,continuity=continuity,references=references)
        communication.concrete(notes,tuple(notes))
        finish(self.run,notes)
        return self.key
