import test from 'node:test';
import assert from 'node:assert/strict';
import { groupKey, selectionFor } from '../src/lib/selection.js';
const group = (id,...files) => ({id,exact:false,files:files.map(assetId=>({assetId,id:id+'/'+assetId,locked:assetId==='cam'}))});
test('Active scope, stable IDs, protected files and overlapping groups',()=>{
 const a=group(1,'cam','x'), b=group(2,'x','y','z'), c=group(3,'a','b');
 const choices = {[groupKey(a)]:['cam','x'],[groupKey(b)]:['x','z'],[groupKey(c)]:['b']};
 assert.deepEqual(selectionFor([a,b],choices),['1/x','2/z']);
 assert.deepEqual(selectionFor([c],choices),['3/b']);
 assert.deepEqual(selectionFor([group(8,'x','cam')],choices),['8/x']);
 assert.deepEqual(selectionFor([group(1,'cam','x','new')],choices),[]);
 assert.deepEqual(selectionFor([a],{}),[]);
});
import {revalidate} from '../src/lib/selection.js';
test('Sync while viewing must preserve the same assets and section',()=>{
 const a=group(1,'cam','x'), b=group(2,'a','b');
 const raw={...group(13,'x','cam'),files:[{id:'x',locked:false},{id:'cam',locked:true}]};
 const snapshot={groups:[raw],trash:[]};
 assert.deepEqual(revalidate([a],['1/x'],snapshot),['13/x']);
 assert.throws(()=>revalidate([a],['1/cam'],snapshot));
 assert.throws(()=>revalidate([b],['2/b'],snapshot));
 assert.throws(()=>revalidate([a],['1/x'],{...snapshot,trash:[{id:'x'}]}));
 const c={...a,category:'screen'};
 assert.deepEqual(selectionFor([c],{[groupKey(a)]:['x']}),[]);
});
import {migrate} from '../src/lib/selection.js';
import {plan} from '../src/lib/rules.js';
test('Merge exact phones into visual match, preserving manual choices only',()=>{
 const g={...group(8,'cam','x','y'),previous:[[true,['x','y']],[false,['cam','x','y']]],exactSets:[['x','y']]};
 for (const f of g.files) f.owner=f.assetId;
 const choices=migrate([g],{[JSON.stringify([true,['x','y']])]:['x']});
 assert.deepEqual(selectionFor([g],choices),['8/x']);
 assert.deepEqual(plan([g]),[]);
 assert.deepEqual(plan([g],'x'),[]);
});
test('Camera-only allows a manual choice but never quick cleanup',()=>{
 const g=group(45,'cam1','cam2');
 g.files.forEach(f=>Object.assign(f,{owner:'cam',cameraOnly:true,locked:true}));
 g.exact=true;
 assert.deepEqual(selectionFor([g],{[groupKey(g)]:['cam1']}),['45/cam1']);
 assert.deepEqual(plan([g],'cam'),[]);
});
import {onPreview, assetKey} from '../src/lib/selection.js';
test('Предвыбор только после просмотра всех превью текущего совпадения',()=>{
 const a=group(1,'cam','x','y'), b=group(2,'cam','z'), choices={};
 assert.deepEqual(onPreview(a,choices,2),[]);
 choices[groupKey(a)] = onPreview(a,choices,3).map(assetKey);
 assert.deepEqual(selectionFor([a,b],choices),['1/x','1/y']);
 choices[groupKey(a)]=['y'];
 assert.deepEqual(onPreview(a,choices,3),[]);
 choices[groupKey(a)]=[];
 assert.deepEqual(onPreview(a,JSON.parse(JSON.stringify(choices)),3),[]);
 assert.deepEqual(onPreview(group(4,'x','y'),{},2),[]);
 assert.deepEqual(onPreview({...a,cameraOnly:true},{},3),[]);
 assert.deepEqual(onPreview({...a,category:'screen'},{},3),[]);
});
import {selectionRules,blockedChoice} from '../src/lib/selection.js';
test('Overlapping pair inside a series: swap without dropping the last copy',()=>{
 const series={...group(1,'a','b','c','d'),quality:'series'},pair=group(2,'c','d');
 const rules=selectionRules([series,pair],new Set());
 const d=series.files[3],chosen=new Set(['a','c']);
 assert.equal(blockedChoice(rules,chosen,d).swap.assetId,'c');
 assert.equal(blockedChoice(rules,new Set(['a']),d),null);
 assert.equal(blockedChoice(selectionRules([series,pair],new Set(['c'])),new Set(),d).swap,null);
 assert.equal(blockedChoice(selectionRules([series,pair,group(3,'a','d')],new Set()),chosen,d).swap,null);
 assert.equal(blockedChoice(selectionRules([group(4,'cam','d')],new Set()),new Set(),d),null);
 assert.equal(blockedChoice(selectionRules([{...series,exactSets:[['a','d']]}],new Set()),chosen,d).type,'exact');
});
test('Quality keeps one frame per series, not one per nested visual pair',()=>{
 const series={...group(1,'a','b','c'),quality:'series',cameraOnly:true};
 const pair={...group(2,'a','b'),cameraOnly:true};
 for(const f of [...series.files,...pair.files]) Object.assign(f,{locked:true,cameraOnly:true});
 const picked=new Set(['a']),trash=new Set();
 const rules=(q,match=pair)=>selectionRules([series,match],trash,q);
 assert.equal(blockedChoice(rules(true),picked,series.files[1]),null);
 assert.ok(blockedChoice(rules(false),picked,series.files[1]));
 assert.ok(blockedChoice(rules(true,{...pair,exact:true}),picked,series.files[1]));
 assert.ok(blockedChoice(rules(true),new Set(['a','b']),series.files[2]));
});
test('Next review survives rescan only when the missing shot was already trashed',()=>{
 const g={...group(1,'a','b','c'),quality:'series'};
 const snapshot={groups:[{...g,id:9,files:g.files.slice(1)}],trash:[{id:'a'}]};
 assert.deepEqual(revalidate([g],['1/b'],snapshot,new Set(['a'])),['9/b']);
 assert.throws(()=>revalidate([g],['1/b'],snapshot));
});
test('One click swaps a visible pair without choosing a hidden or ambiguous keeper',()=>{
 const g={...group(1,'a','b','c'),quality:'series'};
 const [a,b,c]=g.files;
 const rules=selectionRules([g],new Set());
 const picked=new Set(['a','b']);
 assert.equal(blockedChoice(rules,picked,c,[a,c]).swap,a);
 assert.equal(blockedChoice(rules,picked,c,[a,b,c]).swap,null);
 const nested=selectionRules([g,{...group(2,'a','c'),exact:true}],new Set());
 assert.equal(blockedChoice(nested,picked,c,[b,c]).swap,null);
 assert.equal(blockedChoice(nested,picked,c,[a,c]).swap.assetId,'a');
 const pair={...group(3,'a','b'),exact:true};
 assert.equal(blockedChoice(selectionRules([pair],new Set()),new Set(['a']),b,[a,b]).swap.assetId,'a');
});
