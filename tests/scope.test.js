import test from 'node:test';
import assert from 'node:assert/strict';
import { defaults, scopeMatches, plan } from '../src/lib/rules.js';
const mk = (...ids) => ({files:ids.map((owner,id)=>({owner,id,locked:owner==='camera'}))});
test('Protected originals and editable copies',()=>{
 assert.deepEqual(defaults(mk('camera','phone')),[1]);
 assert.deepEqual(defaults(mk('camera','camera')),[]);
 assert.deepEqual(defaults(mk('phone','phone')),[]);
 assert.deepEqual(defaults(mk('camera','camera','phone','new')),[2,3]);
 assert.deepEqual(plan([mk('camera','phone')]),[]);
});
test('Within and across filters',()=>{
 const g=mk('camera','camera','new');
 assert.ok(scopeMatches(g,'within:camera') && scopeMatches(g,'across'));
 assert.ok(!scopeMatches(g,'within:new'));
 assert.ok(scopeMatches(mk('new','new'),'within'));
 assert.ok(!scopeMatches(mk('new','new'),'across'));
});
import {quickSummary} from '../src/lib/rules.js';
test('Camera must match the exact subset, including in mixed visual groups',()=>{
 const g={...mk('camera','d','a','x','y'),exactSets:[[0,1,2],[3,4]]};
 assert.deepEqual(plan([g]),[1,2]);
 assert.equal(quickSummary([g]).manual,1);
 assert.ok(scopeMatches(g,'noExactCamera'));
 assert.deepEqual(plan([{...g,quality:'series'}]),[]);
 for(const flag of ['favorite','livePhoto']){
   g.files[1][flag]=true;
   assert.deepEqual(plan([g]),[]);
   delete g.files[1][flag];
 }
 g.files[0].bin=true;
 assert.deepEqual(plan([g]),[]);
});
