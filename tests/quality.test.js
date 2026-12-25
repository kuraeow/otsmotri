import {test} from 'node:test';
import assert from 'node:assert/strict';
import measure from '../deploy/quality.cjs';
import {groupKey,selectionFor,onPreview,protectedFile} from '../src/lib/selection.js';
import {matchesKind,sectionOf,plan,defaults} from '../src/lib/rules.js';
const files=['a','b'].map((id,i)=>({id:'1/'+id,assetId:id,locked:true,cameraOnly:true,metric:{issues:i?['focus']:[]}}));
const g={quality:'series',cameraOnly:true,exact:false,files};
test('Серии и совпадения с теми же файлами имеют независимые отметки',()=>{
 const duplicate={...g,quality:undefined};
 const choices={[groupKey(duplicate)]:['b']};
 assert.deepEqual(selectionFor([g],choices),[]);
 assert.deepEqual(selectionFor([duplicate],choices),['1/b']);
 assert.deepEqual(onPreview(g,{},2),[]);
 assert.deepEqual(defaults(g),[]);
 assert.deepEqual(plan([g]),[]);
 assert.equal(sectionOf(g),'quality');
 assert.equal(matchesKind(g,'focus'),true);
 assert.equal(matchesKind(g,'motion'),false);
 assert.equal(matchesKind(g,'series'),true);
 assert.equal(protectedFile({...files[0],cameraOnly:false}),true);
 assert.deepEqual(selectionFor([g],{[groupKey(g)]:['a']}),['1/a']);
});
test('Резкие, размытые и смазанные тестовые контуры',()=>{
 function grid(bx,by){
  const w=384,b=Buffer.alloc(w*w);
  for(let i=0;i<b.length;i++){
   const x=i%w,y=Math.floor(i/w);
   const edge=(z,r)=>Math.tanh(Math.sin(z*Math.PI/27)*28/r);
   b[i]=128+Math.round(110*edge(x,bx)*edge(y,by));
  }
  return measure(b,w,w);
 }
 const a=grid(1,1),b=grid(20,20),c=grid(20,1);
 assert.ok(a.center>b.center+20);
 assert.ok(c.dir[1]-c.dir[0]>25);
 assert.equal(measure(Buffer.alloc(384**2),384,384).coverage,0);
});
import {gridScores} from '../src/lib/regions.js';
test('Карта отмечает детали и не присваивает пустому небу низкую резкость',()=>{
 const pixels=new Uint8Array(250*250);
 for(let y=0;y<50;y++)for(let x=0;x<50;x++)pixels[250*y+x]=x%16<8?200:30;
 const grid=gridScores(pixels,250,250);
 assert.equal(grid.length,25);
 assert.ok(grid[0]>50);
 assert.equal(grid[12],null);
 assert.equal(matchesKind({...g,files:[{metric:{issues:[],portrait:{face:50}}}]},'portrait'),false);
});
import {alternative} from '../src/lib/rules.js';
test('Replacement requires a different frame without warnings',()=>{
 const focus={id:'f',metric:{score:30,issues:['focus']}};
 const motion={id:'m',metric:{score:50,issues:['motion']}};
 const clear={id:'c',metric:{score:50,issues:[],portrait:{face:34}}};
 const set={...g,files:[motion,focus,clear]};
 assert.equal(matchesKind(set,'better'),true);
 assert.equal(matchesKind(set,'portrait'),true);
 assert.equal(alternative(set.files,focus),clear);
 assert.equal(alternative(set.files,motion),clear);
 assert.equal(alternative([focus,motion],focus),null);
 assert.equal(matchesKind({...g,files:[motion]},'all'),false);
});
import { candidates } from '../src/lib/rules.js';
import { placement, point } from '../src/lib/lens.js';
test('Shortlist tolerates near ties and excludes warnings',()=>{
 const frame=(score,issues=[])=>({metric:{score,issues}});
 const a=frame(45), b=frame(45), c=frame(42), d=frame(41), e=frame(48,['motion']);
 assert.deepEqual(candidates([a,b,c,d,e]),[a,b,c]);
 assert.deepEqual(candidates([e]),[]);
});
test('Lens uses photograph coordinates ignoring letterbox',()=>{
 const a=placement(600,400,300,600),b=placement(600,400,600,300);
 assert.equal(point(a,100,200),null);
 assert.equal(point(b,300,20),null);
 assert.deepEqual(point(a,250,300),point(b,150,275));
});
