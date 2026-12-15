import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from harness import press as p


class Press(unittest.TestCase):
    def test_preserve_ideas(self):
        concepts=[('question '+str(i),'first','free relation '+str(i),'risk','reason')for i in range(6)]
        sketches=[('move','<path/>')]*3
        d=p.concept_set(concepts,sketches,['move','test'],'x'*64)
        self.assertEqual([r['visual_relation']for r in d['concepts']],[v[2]for v in concepts])
        self.assertRaises(ValueError,p.concept_set,concepts,sketches,['test'],'x'*64)
        self.assertRaises(ValueError,p.concept_set,concepts[:3],sketches,['move'],'x'*64)

    def test_veto_not_automatic_selection(self):
        votes=[('reject','A pale circle','No visible movement','Looks like a button')]*3
        self.assertRaises(ValueError,p.validate_critique,votes,'A',3)
        self.assertEqual(len(p.validate_critique(votes,'none',3)),3)
        self.assertRaises(ValueError,p.validate_critique,votes[:1],'none',3)
        self.assertRaises(ValueError,p.validate_critique,[('keep','pass','pass','pass')]*3,'B',3)


if __name__=='__main__':unittest.main()
