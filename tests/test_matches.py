import unittest
from deploy.matches import combine,check_content

class TestGroups(unittest.TestCase):
 def setUp(self):
  self.files=[dict(id=i,locked=i=='C',owner=i) for i in 'CDA']
  self.merged,=combine([dict(exact=True,date='1',files=self.files[1:]),dict(exact=False,date='2',files=self.files)])
 def check(self,ids,mode):
  check_content(self.merged,ids,[f for f in self.files if f['id'] not in ids],mode,lambda f:f['id'],lambda i:'phone' if i!='C' else 'original')
 def test_manual(self):
  self.assertEqual(len(self.merged['files']),3)
  self.assertEqual(self.merged['exactSets'],[['A','D']])
  self.check('DA','review')
 def test_quick(self):
  with self.assertRaises(ValueError):self.check('A','quick')
  with self.assertRaises(ValueError):self.check('DA','quick')
 def test_guard(self):
  with self.assertRaises(ValueError):self.check('CDA','review')
  self.files[0]['locked']=False
  with self.assertRaises(ValueError):self.check('AD','review')

 def test_camera_digest(self):
  self.files[0]['path']='/example/media/Camera/original.jpg'
  g=dict(exact=True,files=self.files)
  def run(digest):
   check_content(g,'DA',self.files[:1],'quick',lambda f:f['id'],digest)
  run(lambda i:'same')
  with self.assertRaises(ValueError):run(lambda i:i)
  self.files[0]['path']='/example/media/Camera-backup/other.jpg'
  with self.assertRaises(ValueError):run(lambda i:'same')
