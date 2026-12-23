import unittest
from harness.method_quality import frame_audit


class FrameReview(unittest.TestCase):
    def setUp(self):
        self.g={'frame_review':{k:dict(operation='select '+k,space='retain port',alignment='row') for k in 'PAB'}}
        self.g['frame_review']['B']['native_reason']='exact equation'
        self.a=dict(scopes=dict(P=dict(bounds=[0,0,110,50]), A=dict(parent='P',bounds=[2,4,45,40]),
                                B=dict(parent='P',bounds=[55,4,45,40])),
                    modules=dict(select=dict(visual_plan=dict(frames=['A','B']))),
                    objects_in_use=[dict(in_frame='A',material='ticket')],art=[dict(at=[5,6,21,18])])
        self.r=dict(walk=[dict(start='A',end='B',connections=[0])])

    def audit(self,labels=()):
        return frame_audit(self.g,self.a,self.r,labels)

    def test_mounted_and_native(self):
        report,gaps=self.audit()
        self.assertEqual(gaps,[])
        self.assertEqual(report['A']['materials'],['ticket'])
        self.assertIsNotNone(report['B']['inspect_pt'])

    def test_overlap(self):
        self.assertIn('overlaps',str(self.audit([('input',9,(6,6,19,14))])[1]))

    def test_missing_record(self):
        del self.g['frame_review']['B']
        self.assertIn('whitespace',str(self.audit()[1]))

    def test_detached_and_false_parallel(self):
        self.r['walk']=[]
        self.assertIn('sibling',str(self.audit()[1]))
        self.assertIn('Unconnected',str(self.audit()[1]))

    def test_unillustrated(self):
        self.a.update(objects_in_use=[],art=[])
        self.assertIn('ImageGen',str(self.audit()[1]))

    def test_misalignment_and_explained_stagger(self):
        self.a["scopes"]["B"]["bounds"]=[55,10,43,38]
        self.assertIn("aligned sibling",str(self.audit()[1]))
        self.g["frame_review"]["P"]["stagger_reason"]="Branches offset to preserve the respective timestamps"
        self.assertFalse(self.audit()[1])

    def test_orphan_art(self):
        self.a["objects_in_use"][0]["in_frame"]=None
        self.assertIn("assigned",str(self.audit()[1]))

    def test_double_column_canvas(self):
        from harness.plates import spread_lock
        layout={'width_pt':453.544}
        result=spread_lock(layout,448,252,[8.5,9.5],8.5,11)
        self.assertEqual(result['mode'],'spread')
        self.assertAlmostEqual(result['height_pt'],255.1185)
        for dims in [(452,402),(452,518),(896,504),(160,90),(448,0)]:
            with self.assertRaises(ValueError):
                spread_lock(layout,*dims,[8.5,9.5],8.5,11)

class LayeredCards(unittest.TestCase):
    def test_stable_role_washes(self):
        from harness.editorial_color import layered_washes
        cards = {str(i): ['#%02X6677' % (i * 32)] * 12 for i in range(6)}
        palette = layered_washes(cards,'0')
        self.assertEqual(len(palette),8)
        self.assertNotIn('#FFFFFF',palette)
        self.assertEqual(palette, layered_washes(dict(reversed(list(cards.items()))),'0'))
        self.assertNotEqual(palette,layered_washes(cards,'1'))
        with self.assertRaises(ValueError):
            layered_washes({'0':cards['0']},'0')
