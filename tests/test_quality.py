import unittest
from deploy.quality import rating, batches, attach
from deploy.matches import check_content

class Quality(unittest.TestCase):
 def test_types(self):
  m=dict(center=49,outer=83,coverage=7,dir=[55,54,53,52])
  self.assertEqual(rating(m)['issues'],['focus'])
  self.assertEqual(rating(dict(m,dir=[30,71,56,57],outer=50))['issues'],['motion'])
  self.assertFalse(rating(dict(m,coverage=1))['issues'])
  # Directional streaks still have sharp perpendicular edges.
  sharp=rating(dict(center=100,outer=100,coverage=9,dir=[100,100,0,0]))
  motion=rating(dict(center=100,outer=100,coverage=9,dir=[30,100,74,74]))
  self.assertEqual(motion['issues'],['motion'])
  self.assertLess(motion['score'],sharp['score'])
 def test_series(self):
  def row(i):
   r=[None]*18
   r[1]='camera';r[2]=f'/external/Camera/a/{i}.arw';r[8]='preview';r[11]='IMAGE'
   r[16]=f'2026-10-01T12:00:{i:02d}';r[17]='camera'
   return r
  rows={i:row(i) for i in [0,1,2,3,4,9,10,11,12]}
  rows[2][2]='/data/photo.jpg'
  rows[3][2]='/external/Camera/a/3.jpg'
  rows[4][17]='different'
  rows[12][11]='VIDEO'
  parts=list(batches(rows,rows,lambda i:[1] if i!=11 else [-1]))
  self.assertEqual(sorted(parts),[[0,1,9,10],[3],[4],[11]])
 def test_guards(self):
  files={i:dict(id=i,locked=True) for i in 'ab'}
  groups=[dict(files=[files['a'],dict(id='phone',locked=False)])]
  attach(groups,[(['a','b'],'series')],files,files,{i:[None]*8 for i in 'ab'})
  g=groups[-1]
  self.assertFalse(g['files'][0]['cameraOnly'])
  self.assertTrue(g['files'][1]['cameraOnly'])
  self.assertNotIn('category',g)
  with self.assertRaises(ValueError):check_content(g,files,[],'review',None,None)

class Portraits(unittest.TestCase):
 def test_ranking(self):
  from deploy.quality import catalog
  from unittest.mock import patch
  rows={i:[None]*18 for i in 'ab'}
  for r in rows.values():
   r[2]='/external/Camera/a.jpg';r[8]='preview';r[11]='IMAGE'
  metrics={i:dict(center=85,outer=70,coverage=9,dir=[50]*4) for i in rows}
  def sample(score,source):
   return dict(eyes=[score]*2,face=score,source=source,score=score)
  samples={'a':dict(full=sample(18,'original'),preview=sample(55,'preview')),
           'b':dict(full=sample(50,'original'),preview=sample(42,'preview'))}
  with patch('deploy.quality.batches',return_value=[['a','b']]):
   ratings,groups=catalog(rows,metrics,{},samples)
   self.assertEqual(groups[0][0],['b','a'])
   self.assertIn('focus',ratings['a']['issues'])
   del samples['b']['full']
   ratings,groups=catalog(rows,metrics,{},samples)
   self.assertEqual(groups[0][0],['a','b'])
   self.assertEqual(ratings['a']['ranking'],'preview')
 def test_single_portrait_excluded(self):
  from deploy.quality import catalog
  r=[None]*18
  r[2]='/external/Camera/a.jpg';r[8]='preview';r[11]='IMAGE'
  _,groups=catalog({'a':r},{'a':dict(center=30,outer=20,coverage=8,dir=[31]*4)},{},{'a':{'preview':dict(score=30,eyes=[10,20],source='preview')}})
  self.assertFalse(groups)
 def test_unfinished(self):
  from deploy.quality import unfinished
  prev=[dict(quality='series',files=[dict(id=i) for i in 'abc'])]
  self.assertEqual(list(unfinished(prev,'ac',{'b'})),[['a','c']])
  prev[0]['inProgress']=True
  self.assertEqual(list(unfinished(prev,'ac',set())),[['a','c']])
  self.assertFalse(list(unfinished(prev,'a',{'b','c'})))
