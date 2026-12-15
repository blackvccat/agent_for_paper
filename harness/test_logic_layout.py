"""No model calls and no review signatures. Pixel fixtures are synthetic test data."""
import sys
import unittest
import tempfile
import base64
import json
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from harness import logic_layout as audit, flow, test_flow
from harness.test_review_contracts import png
from harness.review_contracts import sha


class Layout(unittest.TestCase):
    def setUp(self):
        case=test_flow.Route()
        case.setUp()
        self.spec=case.s
        self.spec["scopes"]=[dict(id="middle",frame="boundary",members=["filter"],
                                  meaning="Processing within the filtration stage")]
        self.raw=case.raw.replace("</svg>",'<rect id="boundary" x="58" y="10" width="52" height="49" stroke="#AFAFAF" fill="none"/></svg>')

    def test_inline_detail(self):
        group=self.spec['scopes'][0]
        group.update(unfold=True,members=['rain','filter'])
        detail=audit.structure(self.spec)['scopes']['middle']['inside']
        self.assertEqual(detail,dict(entry=['rain'],exit=['filter'],edges=['first'],conditions=[]))
        group['members']=['filter']
        with self.assertRaisesRegex(ValueError,"internal path"):audit.structure(self.spec)
        group['unfold']='yes'
        with self.assertRaisesRegex(ValueError,"boolean"):audit.structure(self.spec)

    def test_real_frame(self):
        profile=flow.check(self.raw,self.spec)["layout"]
        self.assertEqual(profile["scopes"]["middle"]["enters"],["first"])
        self.assertEqual(profile["scopes"]["middle"]["leaves"],["next"])

    def test_zoom_binding(self):
        group=self.spec['scopes'][0]
        group["detail_of"]="rain"
        self.assertEqual(audit.structure(self.spec)["scopes"]["middle"]["detail_of"],"rain")
        group["detail_of"]="filter"
        with self.assertRaisesRegex(ValueError,"overview"):audit.structure(self.spec)

    def test_scene_parent(self):
        scene=dict(groups=[dict(id='box',objects=[dict(id='a',type='icon')])],
                   objects=[dict(id='b',type='box'),dict(id='c',type='box')],
                   connectors=[{'from':{'id':'a'},'to':{'id':k}} for k in ['b','c']])
        r=dict(grouping='A shared stage',route_space='The branches separate',reference_key='Rightward transfer',
               scopes=dict(box='Source inside stage'),junctions=dict(a='Two outgoing transfers'))
        with self.assertRaisesRegex(ValueError,'signal origins'):
            audit.scene_layout(dict(trace=dict(layout=r)),scene)
        r['outlets']={'a':dict(kind='shared',source='Both see the same icon',
            signals={'edge-1':'Observe state at B','edge-2':'Retain that state at C'})}
        audit.scene_layout(dict(trace=dict(layout=r)),scene)
        r['scopes']={}
        with self.assertRaisesRegex(ValueError,'scopes'):audit.scene_layout(dict(trace=dict(layout=r)),scene)

    def test_wrong_frame_membership(self):
        self.spec["scopes"][0]["members"]=["rain"]
        with self.assertRaisesRegex(ValueError,"outside frame"):flow.check(self.raw,self.spec)

    def test_wrong_route(self):
        from PIL import Image
        mask=lambda _:Image.new("L",(80,50),255)
        labels=dict(rain=(2,4,8,8),filter=(100,6,110,13),map=(130,1,159,10))
        self.spec["scopes"][0]["members"]=["rain"]
        with self.assertRaisesRegex(ValueError,"through frame"):
            audit.check_frames(self.spec,mask,labels,dict(next=[(12,22)]),1)

    def test_fork_and_crossing(self):
        spec=self.spec
        spec["links"].append(test_flow.edge("bypass","rain","map",[(48,3),(48,61)]))
        info=audit.structure(spec)
        self.assertEqual(info["near_routes"],[["bypass","first"]])
        self.assertEqual(set(info["junctions"]),{"rain","map"})
        notes=dict(grouping="Near the filter",route_space="Outside the filter boundary",
           reference_key="The bypass has an independent signal",
           scopes=dict(middle="Filter is an isolated operation"),
           junctions=dict(rain="Direct and filtered branches",map="Both branches lead to the map"))
        row=dict(trace=dict(layout=notes))
        notes["near_routes"]=[dict(edges=["first","bypass"],reading="Crossing is not a join")]
        with self.assertRaisesRegex(ValueError,"local scope"):audit.check_read(row,spec)
        spec['scopes'][0].update(members=['rain','filter'],frame=None)
        with self.assertRaisesRegex(ValueError,"Unassigned"):audit.check_read(row,spec)
        spec["scopes"].append(dict(id="result",members=["filter","map"],meaning="Projection of filtered values"))
        notes["scopes"]["result"]="The final grid uses two signals"
        pairs=notes.pop('near_routes')
        with self.assertRaisesRegex(ValueError,"nearby"):audit.check_read(row,spec)
        notes["near_routes"]=pairs
        self.assertGreater(info["junctions"]["rain"]["span_pt"],20)
        with self.assertRaisesRegex(ValueError,"signal origins"):audit.check_read(row,spec)
        notes["outlets"]={"rain":dict(kind="shared",source="Both routes start at the same rainfall record",
            signals=dict(first="Filter the original reading"))}
        with self.assertRaisesRegex(ValueError,"outgoing edge"):audit.check_read(row,spec)
        signals=notes["outlets"]["rain"]["signals"]
        signals["bypass"]=signals["first"]
        with self.assertRaisesRegex(ValueError,"Individual observations"):audit.check_read(row,spec)
        signals["bypass"]="Map the raw observation directly"
        audit.check_read(row,spec)
        notes['junctions'].pop("map")
        with self.assertRaisesRegex(ValueError,"junctions"):audit.check_read(row,spec)


class Illustration(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.p=Path(d.name)
        self.scene=self.p/'scene.json'
        self.objs=[]
        body=''
        for k,x,colour in [('symbol',4,(20,92,90)),('source',60,(122,60,31))]:
            png(self.p/(k+'.png'),colour,width=30,height=24)
            asset=self.p/(k+'.png')
            slot=dict(asset_kind='concept_icon',allow_generation=True,semantic_subject='Abstract memory symbol')
            if k=='source':
                slot=dict(asset_kind='experimental_image',allow_generation=False,semantic_subject='Input',
                          source_anchor='Supplied observation',source_sha256=sha(asset))
            self.objs.append(dict(type='image',id=k,path=asset.name,asset_slot=slot))
            encoded=base64.b64encode(asset.read_bytes()).decode()
            body+=f'<g id="{k}"><image x="{x}" y="5" width="30" height="24" href="data:image/png;base64,{encoded}"/></g>'
        self.svg='<svg xmlns="http://www.w3.org/2000/svg" width="100" height="50" viewBox="0 0 100 50">'+body+'<path d="M10 40H92" stroke="#272727"/></svg>'
        self.save()

    def save(self,edges=()):
        self.scene.write_text(json.dumps(dict(objects=self.objs,connectors=edges)))

    def test_removed_only_concept(self):
        from PIL import Image
        import io
        files,info,_=audit.separate(self.svg,self.scene)
        self.assertEqual(info["optional"],['symbol'])
        im=Image.open(io.BytesIO(files['without-concepts.png']))
        full=Image.open(io.BytesIO(files['full.png']))
        self.assertEqual(im.getpixel((200,205)),(255,255,255))
        self.assertNotEqual(full.getpixel((200,205)),im.getpixel((200,205)))
        self.assertEqual(im.getpixel((850,201)),(122,60,31))
        self.assertNotIn(b'base64',files['geometry.svg'])

    def test_no_endpoint(self):
        self.save([{"from":{"id":"symbol"},"to":{"id":"source"}}])
        with self.assertRaisesRegex(ValueError,"endpoint"):audit.separate(self.svg,self.scene)

    def test_no_generated_evidence(self):
        self.objs[1]["asset_slot"]["allow_generation"]=True
        self.save()
        with self.assertRaisesRegex(ValueError,"allow_generation"):audit.separate(self.svg,self.scene)

    def test_identity_and_replay(self):
        from harness.svg_validator import validate_svg_bytes
        self.assertEqual(validate_svg_bytes(self.svg.encode())['status'],'fail')
        with self.assertRaisesRegex(ValueError,"Unregistered"):
            audit.separate(self.svg.replace('id="symbol"','id="alias"'),self.scene)
        png(self.p/'symbol.png',(255,0,0))
        with self.assertRaisesRegex(ValueError,"differs"):audit.separate(self.svg,self.scene)

    def test_need_independent_read(self):
        with self.assertRaisesRegex(ValueError,'full plate'):
            audit.read_scene(self.svg,self.scene,dict(studio={}))
        path=self.p/'figure.svg'
        path.write_text(self.svg)
        report=audit.command(SimpleNamespace(svg=path,scene=self.scene,out_dir=self.p/'proof'))
        self.assertFalse(report['approved'])


if __name__=='__main__':
    unittest.main()
