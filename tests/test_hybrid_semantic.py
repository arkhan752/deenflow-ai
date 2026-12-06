import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"topics"))
from hybrid_semantic import decide,concepts
class Hybrid(unittest.TestCase):
    def test_neighbours(self):
        self.assertEqual(decide(.60,.658876,.82,"Padosi ki zaroorat poochhein.","Hamsaye ka khayal karein.")[0],"HOLD")
    def test_kinship(self):
        self.assertEqual(decide(.51,.658876,.82,"Rishtedaron ki khairiyat.","Khandani talluq ko joriye.")[0],"HOLD")
    def test_anger(self):
        self.assertEqual(decide(.60,.658876,.82,"Gusse mein jawab na dein.","Narazgi ke lamhe mein ruk jaein.")[0],"HOLD")
    def test_charity(self):
        self.assertEqual(decide(.50,.658876,.82,"Zarooratmand ka naam zahir na karein.","Khairat ko dikhawa na banayein.")[0],"HOLD")
    def test_distinct_not_blocked_by_generic_words(self):
        self.assertEqual(decide(.60,.658876,.82,"Namaz ka waqt rakhein.","Rishtedaron ka khayal rakhein.")[0],"PASS")
    def test_no_weakened_embedding_hold(self):
        self.assertEqual(decide(.70,.658876,.82,"Namaz.","Rishtedari.")[0],"HOLD")
        self.assertEqual(decide(.90,.658876,.82,"Namaz.","Rishtedari.")[0],"REJECT")
    def test_exact_normalized(self):
        self.assertEqual(decide(.2,.658876,.82,"  Saaf rakhein.","saaf rakhein.")[0],"REJECT")
if __name__=="__main__":unittest.main()
