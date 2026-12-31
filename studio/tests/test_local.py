"""Run with the staged embedded runtime in a temporary directory."""
import os,sys,unittest,tempfile,json
from pathlib import Path
from unittest.mock import patch
work=tempfile.TemporaryDirectory()
os.environ["FUZZLE_HOME"]=work.name
import storage as db,media,intelligence as ai,assistance as a
db.configure()

class Contracts(unittest.TestCase):
    def test_model_status_isolation(self):
        a.remember(a.KILO,a.NEMOTRON,True,"Unavailable")
        a.remember(a.KILO,a.PARTICLE,True,elapsed=5.45)
        a.remember(a.KILO,a.NEMOTRON,False,elapsed=8)
        x=a.state(a.KILO)["byModel"]
        self.assertEqual(x[a.NEMOTRON]["visionState"],"Unavailable")
        self.assertEqual(x[a.NEMOTRON]["textState"],"Ready")
        self.assertEqual(x[a.PARTICLE]["visionState"],"Ready")
        self.assertNotIn("textState",x[a.PARTICLE])
    def test_brief_permissions(self):
        import time
        a.state(a.KILO,authenticated=True,catalogTime=time.time(),offers=[dict(id=a.ULTRA,paid=True)])
        approved=dict(approved=True,brief="A fictional case",model=a.ULTRA)
        with patch.object(a,"kilo") as send:
            with patch.object(db,"prefs",return_value=dict(engine=a.KILO,model=a.ULTRA)):
                with self.assertRaisesRegex(ValueError,"paid"):a.send_brief(approved)
                with self.assertRaisesRegex(ValueError,"confirm"):a.send_brief(dict(approved,model=a.NEMOTRON))
                with self.assertRaisesRegex(ValueError,"confirm"):a.send_brief(dict(approved,approved=False))
            with patch.object(db,"prefs",return_value=dict(profile="Offline")):
                with self.assertRaisesRegex(ValueError,"Offline"):a.send_brief(approved)
            send.assert_not_called()
    def test_invalid_session_rejected(self):
        with patch.object(a,"command") as cli:
            with self.assertRaises(ValueError):a.desktop_session("--help")
            cli.assert_not_called()
    def test_unsupported_model_and_cost(self):
        row=dict(id=a.NEMOTRON,status="active",capabilities=dict(input=dict(image=True)),cost=dict(input=0,output=0))
        def listing():return "kilo/"+a.NEMOTRON+"\n"+json.dumps(row)
        self.assertTrue(a.offers(listing())[0]["vision"])
        row["cost"]["output"]=1
        self.assertEqual(a.offers(listing()),[])
    def test_reserved_devices(self):
        for x in ['CON','con.txt','LPT4','COM1','aux','PRN']: self.assertTrue(db.slug(x).startswith('_'))
        self.assertLessEqual(len(db.slug('あ'*250)),44)
        self.assertNotIn(':',db.slug('a:b'))

    def test_overlap(self):
        prev=dict(start=1,end=15,quote='This narrative tells a funny story about space travel')
        self.assertFalse(ai.fresh(dict(prev,start=14,end=24,quote=''),[prev]))
        self.assertFalse(ai.fresh(dict(prev,start=25,end=38),[prev]))
        self.assertTrue(ai.fresh(dict(start=25,end=38,quote='Music production guide'),[prev]))

    def test_low_space(self):
        from collections import namedtuple
        Disk=namedtuple('Disk','total used free')
        with patch.object(db.shutil,'disk_usage',return_value=Disk(100*db.GB,97*db.GB,3*db.GB)):
            self.assertEqual(db.drive_budget(db.ROOT)['cap'],0)
            with self.assertRaises(OSError):db.guard(4*db.GB)

    def test_reconnect(self):
        with patch.object(db,'volume',return_value='unknown disk'):
            with self.assertRaises(OSError):db.guard()

    def test_scratch(self):
        p=db.ROOT/'secondary'
        s=dict(assistant=str(p),mode='Custom',cap=.02,reserve=1,volume=db.volume(p))
        with db.scratch(1024,s) as (d,valid):
            self.assertIn(p,d.parents)
            db.cleanup(d.parent)
            self.assertTrue(d.exists())
            valid()
            with patch.object(db,'volume',return_value='wrong'):
                with self.assertRaises(OSError):valid()
        self.assertFalse(d.exists())
        other=d.parent/'personal.txt'
        other.write_text('keep')
        db.cleanup(d.parent)
        self.assertTrue(other.exists())
        with db.scratch(32*1024*1024,s) as (d,valid):self.assertIn(db.ROOT/'Cache',d.parents)
        with db.scratch(1024,dict(s,volume='unplugged')) as (d,valid):self.assertIn(db.ROOT/'Cache',d.parents)

    def test_caption_safety(self):
        self.assertEqual(media.escape(r'{\b1}Hi'),'b1Hi')
        self.assertEqual(media.stamp(65.2),'0:01:05.20')

    def test_no_overspend_or_links(self):
        with self.assertRaises(ValueError):db.cleanpath('../Temp')
        p=db.ROOT/'scratch'
        budget=db.drive_budget(p)
        self.assertLessEqual(budget['cap'],min(8*db.GB,budget['free']*.05))
        self.assertGreaterEqual(budget['reserve'],20*db.GB)

    def test_analysis_reuse_and_variations(self):
        a=dict(energy=[.01,.1,.2],segments=[],points=[])
        a['candidates']=ai.pool(a,180,30)
        p=dict(duration=180,batch=0,clips=[])
        opt=dict(editing='Find highlights',count=2,length=30)
        first=ai.discover(p,a,opt,dict(engine='Signals'))
        p['clips']=first
        second=ai.discover(p,a,opt,dict(engine='Signals'))
        self.assertTrue(second)
        self.assertTrue(all(ai.fresh(c,first) for c in second))

if __name__=='__main__':unittest.main(verbosity=2)
