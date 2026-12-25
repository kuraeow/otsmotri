"""Exercise the deployed action handler with synthetic local files and fake Immich rows."""
from contextlib import chdir
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase, mock
from uuid import uuid4
import hashlib, importlib.util, json, sys, tempfile
from deploy import camera, matches

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

class QualityTrash(TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.library = root/'Camera'
        self.bin = root/'test-trash'
        for path in [self.library,self.bin,root/'actions'/'history']:
            path.mkdir(parents=True)
        self.enterContext(mock.patch.multiple(camera, ROOT=self.library, BIN=self.bin, PREFIX=self.library))
        spec = importlib.util.spec_from_file_location('mock_ops',Path(camera.__file__).with_name('ops.py'))
        self.ops = importlib.util.module_from_spec(spec)
        common = SimpleNamespace(resolve=lambda s:(self.library/Path(s).name,str(self.library/Path(s).name),True),digest=digest)
        self.enterContext(mock.patch.dict(sys.modules,common=common,camera=camera,matches=matches))
        old_path = list(sys.path)
        with mock.patch.multiple(sys.modules['__main__'],create=True,sql=None,api=None,retention=lambda:30):
            try: spec.loader.exec_module(self.ops)
            finally: sys.path[:]=old_path
        self.enterContext(chdir(root/'actions'))
        self.files = []
        for i in range(3):
            p=self.library/f'synthetic-{i}.arw'
            p.write_bytes(bytes([i])*256)
            self.files.append(dict(id=str(uuid4()),owner='C',path=str(p),size=256,name=p.name,locked=True,cameraOnly=True))
        self.ops.assets=lambda ids:{f['id']:[f['id'],'C','/external/Camera/'+f['name'],'active',True,'camera',False,'timeline',None,None,False] for f in self.files if f['id'] in ids}
        self.groups=[dict(id=1,exact=False,category='motion',quality='motion',files=self.files[:1]),
                     dict(id=2,exact=False,quality='series',cameraOnly=True,files=self.files[1:])]
    def call(self,action,*indices):
        Path('../manifest.json').write_text(json.dumps(dict(groups=self.groups,updated='test')))
        ids=[('' if action=='restore' else '1/' if i==0 else '2/')+self.files[i]['id'] for i in indices]
        return self.ops.dispatch(dict(action=action,version='test',ids=ids))
    def test_review_restore(self):
        self.assertEqual(self.call('review',0,1)['count'],2)
        self.assertEqual(len(list(self.library.iterdir())),1)
        self.assertEqual(self.call('restore',0,1)['count'],2)
        for i,f in enumerate(self.files):
            self.assertEqual(Path(f['path']).read_bytes(),bytes([i])*256)
    def test_reject_last_quick_and_mixed(self):
        with self.assertRaises(ValueError): self.call('review',1,2)
        with self.assertRaises(ValueError): self.call('quick',0)
        self.groups.append(dict(id=3,exact=False,files=[self.files[0],dict(id='phone',locked=False)]))
        with self.assertRaises(ValueError): self.call('review',0)
        self.assertEqual(len(list(self.library.iterdir())),3)
    def test_series_can_discard_visual_pair_but_not_whole_series(self):
        self.groups[1]['files']=list(self.files)
        pair=dict(id=3,exact=False,cameraOnly=True,files=self.files[1:])
        self.groups.append(pair)
        def review(ids):
            Path('../manifest.json').write_text(json.dumps(dict(groups=self.groups,updated='test')))
            return self.ops.dispatch(dict(action='review',version='test',ids=ids))
        with self.assertRaises(ValueError):review(['3/'+f['id'] for f in self.files[1:]])
        with self.assertRaises(ValueError):review(['2/'+f['id'] for f in self.files])
        pair['exact']=True
        with self.assertRaises(ValueError):self.call('review',1,2)
        pair['exact']=False
        self.assertEqual(self.call('review',1,2)['count'],2)
        self.assertEqual(len(list(self.library.iterdir())),1)
        with self.assertRaises(ValueError):review(['2/'+self.files[0]['id']])
        self.assertEqual(self.call('restore',1,2)['count'],2)
