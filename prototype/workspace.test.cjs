const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');
function model(){
 const src=fs.readFileSync(path.join(__dirname,'workspace.js'),'utf8');
 new vm.Script(src);
 return vm.runInNewContext(src.split('// DOM')[0]+'\n({cases,match,edit,escapeText})');
}
test('search by short ID, title or comment',()=>{
 const {cases,match,edit}=model();
 assert.equal(cases.filter(c=>match(c,'ver184')).length,1);
 assert.ok(match(cases[0],'delivery'));
 edit(cases[0],'comment','Edge condition');
 assert.ok(match(cases[0],'edge condition'));
});
test('review requires a reason, preserves evidence, metadata stays local to a case',()=>{
 const {cases,edit}=model(), c=cases[0];
 assert.equal(edit(c,'Dismiss','  '),false);
 assert.equal(edit(c,'verdict','Passed'),false);
 assert.equal(edit(c,'priority','High'),true);
 assert.notEqual(cases[1].priority,'High');
 assert.equal(edit(c,'Acknowledge','confirmed'),true);
 assert.equal(c.verdict,'Verified');
 assert.equal(c.review,'Acknowledged');
 assert.equal(c.events.length,2);
});
test('unsafe text stays inert and blank notes are rejected',()=>{
 const {escapeText,edit,cases}=model();
 assert.ok(!escapeText('<img onerror="bad">').includes('<'));
 assert.equal(edit(cases[0],'comment',' '),false);
});
test('returning to the initial URL does not push another navigation',()=>{
 const src=fs.readFileSync(path.join(__dirname,'workspace.js'),'utf8');
 const location={hash:''};
 const context={location,modal:{open:false},body:{classList:{contains(){return false}}},render(){},$:()=>({focus(){}})};
 vm.runInNewContext(src.split('// DOM')[0]+"\nlet item=cases[1],page='Inbox',selected=0;\n"+src.slice(src.indexOf('function navigate'),src.indexOf('async function copy'))+'\nroute()',context);
 assert.equal(location.hash,'');
});
test('menus stay on screen and flip above bottom anchors',()=>{
 const src=fs.readFileSync(path.join(__dirname,'workspace.js'),'utf8');
 const place=vm.runInNewContext(src.split('// DOM')[0]+'\nplaceMenu');
 const r=place({left:350,bottom:590,top:560},238,210,390,610);
 assert.equal(r.left,144);assert.ok(r.top+210<=560);
 assert.equal(place({left:10,bottom:40,top:10},190,220,800,600).top,44)
});
test('priority keys and filtered reviews cannot change verification',()=>{
 const src=fs.readFileSync(path.join(__dirname,'workspace.js'),'utf8');
 const {choices,cases,visible}=vm.runInNewContext(src.split('// DOM')[0]+'\n({choices,cases,visible})');
 assert.equal(choices.priority[0],'No priority');assert.equal(choices.priority[3],'Medium');
 assert.equal(visible(cases,'Investigations','Verified').length,1);
 cases[0].review='Dismissed';assert.equal(visible(cases,'Active','Verified').length,0);
 assert.equal(visible(cases,'Reviewed','Verified')[0].id,184);
});
test('copied references exclude local folders, credentials and URL parameters',()=>{
 const src=fs.readFileSync(path.join(__dirname,'workspace.js'),'utf8');
 const ref=vm.runInNewContext(src.split('// DOM')[0]+'\ncaseReference',{URL});
 assert.equal(ref('file:///private/demo/Veritas-Frontend.html#old',184),'Veritas-Frontend.html#VER-184');
 assert.equal(ref('https://user:pass@example.test/view?secret=1',182),'https://example.test/view#VER-182');
});
