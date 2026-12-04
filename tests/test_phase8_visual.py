"""Phase 8 synthetic render and safety tests; no cloud requests."""
import base64,copy,io,json,os,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image,ImageDraw
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"visual"))
import renderer as r
import background as b
class BackgroundTests(unittest.TestCase):
    def test_all_topics_have_distinct_visuals(self):
        topics=json.loads((ROOT/"data/topics/seed_topics.json").read_text())["topics"]
        prompts=[b.build_prompt(t["topic_id"]) for t in topics]
        self.assertEqual(len(prompts),50)
        self.assertEqual(len(set(prompts)),50)
        for t,prompt in zip(topics,prompts):
            self.assertIn(t["title"],prompt)
            self.assertNotIn("{{",prompt)
    def test_unknown_topic_blocks_before_inference(self):
        with patch.dict(os.environ,{"FREE_PLAN_CONFIRMED":"true"},clear=True),patch.object(b.cf,"api") as api:
            with self.assertRaises(b.VisualError):b.generate("unused",topic_id="unknown")
            api.assert_not_called()
    def test_invalid_images(self):
        for value in ("invalid",base64.b64encode(b"not image").decode(),None):
            with self.assertRaises(b.VisualError):b.decode_image({"image":value})
    def test_image_decode(self):
        out=io.BytesIO();Image.new("RGB",(512,512),"green").save(out,format="PNG")
        self.assertEqual(b.decode_image({"image":base64.b64encode(out.getvalue()).decode()}).size,(512,512))
    def test_no_quota_no_call(self):
        with patch.dict(os.environ,{},clear=True),patch.object(b.cf,"api") as api:
            with self.assertRaises(b.VisualError):b.generate("unused")
            api.assert_not_called()
    def test_attempt_limit(self):
        with patch.dict(os.environ,{"FREE_PLAN_CONFIRMED":"true"},clear=True),patch.object(b.cf,"api") as api:
            with self.assertRaises(b.VisualError):b.generate("unused",3)
            api.assert_not_called()
class RendererTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        cls.out=Path(cls.temp.name)/"slides"
        cls.manifest=r.render(cls.out)
    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()
    def test_five_files(self):
        self.assertEqual(len(self.manifest["slides"]),5)
        self.assertTrue(r.validate(self.out,self.manifest))
        self.assertFalse(self.manifest["publishable"])
    def test_rtl_source_integrity(self):
        data=json.loads((self.out/"test-input.json").read_text())
        for slide,key,record in ((1,"arabic",data["evidence"]["quran"]),(1,"urdu",data["evidence"]["quran"]),(2,"urdu",data["evidence"]["hadith"])):
            block=next(x for x in self.manifest["slides"][slide]["blocks"] if x["field"]==key)
            self.assertEqual(block["text"],record[key])
            self.assertEqual(block["source_sha256"],record[key+"_sha256"])
            self.assertEqual(block["direction"],"rtl")
    def test_complete_hadith_reference_and_grade(self):
        data=json.loads((self.out/"test-input.json").read_text())
        h=data["evidence"]["hadith"]
        blocks={b["field"]:b for b in self.manifest["slides"][2]["blocks"]}
        for key in ("reference","grade","attribution","id","version","source_url","source_notice"):
            b=blocks["credit_"+key]
            self.assertEqual(b["source_value"],h[key])
            self.assertEqual(b["source_value_sha256"],r.sha(h[key].encode()))
        m=copy.deepcopy(self.manifest);m["slides"][2]["blocks"]=[b for b in m["slides"][2]["blocks"] if b["field"]!="credit_grade"]
        with self.assertRaisesRegex(r.VisualError,"evidence block missing"):r.validate(self.out,m)
    def test_manifest_tamper(self):
        m=copy.deepcopy(self.manifest)
        m["slides"][1]["blocks"][0]["text"]+="x"
        with self.assertRaises(b.VisualError):r.validate(self.out,m)
    def test_hash_tamper(self):
        m=copy.deepcopy(self.manifest);m["slides"][0]["sha256"]="0"*64
        with self.assertRaises(b.VisualError):r.validate(self.out,m)
    def test_overflow_rejected(self):
        d=ImageDraw.Draw(Image.new("RGB",(1080,1350)))
        with self.assertRaises(b.VisualError):r.block(d,"Long text "*200,(72,100,200,120),"latin",40,34,[],"overflow")
    def test_devanagari_rejected(self):
        with self.assertRaises(b.VisualError):r.check_text("\u0928\u092e\u0938\u094d\u0924\u0947","latin")
    def test_wrong_hash_rejected(self):
        d=ImageDraw.Draw(Image.new("RGB",(1080,1350)))
        with self.assertRaises(b.VisualError):r.block(d,"fixture",(72,100,400,200),"latin",40,34,[],"test",expected_hash="0"*64)
    def test_real_content_blocked(self):
        data=json.loads((self.out/"test-input.json").read_text());data["evidence"]["kind"]="VERIFIED_SOURCE"
        p=Path(self.temp.name)/"real.json";p.write_text(json.dumps(data))
        with self.assertRaises(r.ce.EditorialError):r.render(Path(self.temp.name)/"real",input_path=p)
if __name__=="__main__":unittest.main(verbosity=2)
