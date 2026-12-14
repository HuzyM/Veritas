const cases=[
 [184,'$50 orders lost free delivery','Verified','Orders of exactly $50 now incur a delivery fee. The approved rule includes the threshold.','Orders of $50 or more qualify for free delivery.','Paid','Medium','Regression'],
 [183,'Delivery charge varies at $50','Inconclusive','The same input produced two different outcomes. Repeat the investigation before deciding.','Orders of $50 or more qualify for free delivery.','Paid / Free','Low','Flaky test'],
 [182,'Free delivery threshold changed','Potential','Delivery changed at $50. The applicable requirement is missing.','No approved rule available for this revision.','Paid','Medium','Needs context']
].map(([id,title,verdict,summary,rule,observed,priority,label],i)=>({id,title,verdict,summary,rule,observed,priority,label,owner:i===1?'Unassigned':'Alex',star:i===0,events:[],review:'',draft:''}));
function match(c,q){
 return [c.title,c.summary,c.label,c.verdict,'VER-'+c.id,...c.events].join(' ').toLowerCase().replaceAll('-','').includes(q.trim().toLowerCase().replaceAll('-',''));
}
const choices={priority:['No priority','Urgent','High','Medium','Low'],owner:['Alex','Unassigned'],label:['Regression','Flaky test','Needs context']};
function edit(c,action,value){
 value=value.trim();
 if(!value||value.length>800)return false;
 if(['Dismiss','Acknowledge'].includes(action)){
   c.review=action==='Dismiss'?'Dismissed':'Acknowledged';
   c.events.unshift(c.review+' · '+value);
 }else if(action==='comment')c.events.unshift(value);
 else if(Object.hasOwn(choices,action)&&choices[action].includes(value)){
   c[action]=value;c.events.unshift('Changed '+action+' to '+value);
 }else return false;
 return true;
}
function escapeText(v){return String(v).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')}
function placeMenu(rect,width,height,w,h){
 const y=rect.bottom+4;
 return {left:Math.max(8,Math.min(rect.left,w-width-8)),
  top:Math.max(8,Math.min(h-height-8,y+height<=h-8?y:rect.top-height-4))};
}
function visible(all,p,filter){
 return all.filter(c=>(filter==='All'||c.verdict===filter)&&
  (p==='My reviews'?c.owner==='Alex':['Inbox','Active'].includes(p)?!c.review:p==='Reviewed'?!!c.review:true))
}
function caseReference(href,id){
 const url=new URL(href);
 const base=url.protocol==='file:'?url.pathname.split('/').pop():url.origin+url.pathname;
 return base+'#VER-'+id;
}
// DOM
const $=id=>document.getElementById(id), body=document.body, modal=$('modal');
const paths={
 filter:'M3 6h18 M6 12h12 M10 18h4',
 search:'M17 17l5 5 M18 10a8 8 0 1 1-16 0 8 8 0 0 1 16 0',
 edit:'M20 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h6 M10 11l9-9 3 3-9 9-4 1z',
 inbox:'M3 12l4-8h10l4 8v7H3z M3 12h5l2 3h4l2-3h5',
 reviews:'M8 6l-6 6 6 6 M16 6l6 6-6 6',
 layers:'M2 7l10-5 10 5-10 5z M2 12l10 5 10-5 M2 17l10 5 10-5',
 branch:'M6 3v12 M6 15a3 3 0 1 0 .1 0 M18 3a3 3 0 1 0 .1 0 M18 9q0 8-9 9',
 star:'M12 2l3 6 7 1-5 5 1 7-6-3-6 3 1-7-5-5 7-1z',
 link:'M9 15l6-6 M10 6l2-2a5.65 5.65 0 0 1 8 8l-2 2 M14 18l-2 2a5.65 5.65 0 0 1-8-8l2-2',
 copy:'M9 9h12v12H9z M15 6V3H3v12h3',
 file:'M5 2h9l5 5v15H5z M14 2v6h5 M9 13h6 M9 17h5',
 ok:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0 M7 12l3 3 7-7',
 fail:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0 M9 9l6 6 M15 9l-6 6',
 clock:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0 M12 6v6l4 2',
 person:'M17 8a5 5 0 1 1-10 0 5 5 0 1 1 10 0 M3 21a9 7 0 0 1 18 0',
 priority:'M5 19v-4 M12 19V9 M19 19V4', tag:'M3 3h10l9 9-10 10-9-9z M8 8h.1',
 play:'M6 3l14 9-14 9z', more:'M4 12h.2 M12 12h.2 M20 12h.2',
 menu:'M3 4h18v16H3z M9 4v16', close:'M5 5l14 14 M5 19L19 5',
 settings:'M3 7h6m5 0h7 M3 17h10m5 0h3 M14 7a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0 M18 17a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0',
 chat:'M3 4h18v13H9l-6 4z', arrow:'M5 19L19 5 M6 5h13v13',
 send:'M12 20V4 M5 11l7-7 7 7', down:'M6 9l6 6 6-6',
 list:'M8 5h13 M8 12h13 M8 19h13 M3 5h.5 M3 12h.5 M3 19h.5'
};
const icon=k=>k?'<svg aria-hidden="true" viewBox="0 0 24 24" class="i '+k+'"><path d="'+paths[k]+'"/></svg>':'';
function btn(a,t,k='',cls='',tip=''){
 return '<button type="button" data-act="'+a+'" class="'+cls+'" '+(tip?'data-tip="'+tip+'" aria-label="'+tip+'"':'')+'>'+icon(k)+t+'</button>';
}
const face='<span class="face">AL</span>';
let item=cases[0], page='',selected=0, menuActions=[],index=0,timer;
function notify(msg){$('notice').textContent=msg;clearTimeout(timer);timer=setTimeout(()=>$('notice').textContent='',2600)}
let filter='All',compactRows=false,anchor=null;
const mobileNav=matchMedia('(max-width: 820px)');
function sideToggle(){return $('top').querySelector('[data-act=sidebar]')}
function updateSidebarState(){
 const expanded=mobileNav.matches?body.classList.contains('navOpen'):!body.classList.contains('fold');
 sideToggle().setAttribute('aria-expanded',String(expanded));
}
function setDrawer(open,restore=true){
 body.classList.toggle('navOpen',open);
 $('workspace').inert=open;
 $('skip').inert=open;
 updateSidebarState();
 if(open){
  const active=$('side').querySelector('button.active');
  const target=active&&!active.closest('details:not([open])')?active:$('side').querySelector('.identity');
  target.focus()
 }
 else if(restore)sideToggle().focus()
}
mobileNav.addEventListener('change',()=>{
 if(!mobileNav.matches&&body.classList.contains('navOpen'))setDrawer(false);
 else{
  updateSidebarState();
  if(mobileNav.matches&&$('side').contains(document.activeElement))sideToggle().focus();
 }
});
const folded=new Set();
function group(title,html){
 return '<details data-section="'+title+'" '+(folded.has(title)?'':'open')+'><summary>'+title+icon('down')+'</summary>'+html+'</details>'
}
function nav(name,k,extra=''){
 return btn('page:'+name,name+extra,k,(page||'Investigations')===name?'active':'')
}
function sidebar(){
 const y=$('side').scrollTop;
 $('side').innerHTML='<div class="brand">'+btn('settings','<span class="teamMark">V</span>Veritas'+icon('down'),'','identity','Workspace menu')+
 btn('search','','search','','Search (/)')+btn('comment','','edit','','Write a comment')+'</div>'+
 nav('Inbox','inbox','<span class="count">'+cases.filter(c=>!c.review).length+'</span>')+nav('My reviews','reviews')+nav('Investigations','branch')+
 group('Workspace',nav('Repositories','layers')+nav('Views','list'))+
 group('Favorites',cases.filter(c=>c.star).map(c=>btn('open:'+c.id,c.id===184?'Delivery pricing':'VER-'+c.id,'star')).join('')||'<small>No favorites</small>')+
 group('Your teams',group('Checkout',nav('All reviews','list')+nav('Active','play')+nav('Reviewed','ok')))+
 '<footer>'+btn('settings',face+' Alex')+btn('help','?','','round','Keyboard shortcuts (?)')+'</footer>';
 $('side').scrollTop=y;
}
$('side').addEventListener('toggle',e=>{
 if(e.target.dataset.section)folded[e.target.open?'delete':'add'](e.target.dataset.section)
},true);
function render(){
 sidebar();
 $('top').innerHTML=btn('sidebar','','menu','collapse','Toggle sidebar (Ctrl+B)')+'<span class="crumb">'+icon('layers')+'Checkout</span><i>›</i>'+
 btn('page:Investigations',page||'Investigations')+(page?'':'<i>›</i><span class="issueName">VER-'+item.id+' <span>'+item.title+'</span></span>'+btn('star','','star',item.star?'saved':'','Toggle favorite (Alt+F)'))+
 btn('commands','','more','','Commands (Ctrl+K)')+'<span class="push"></span>'+
 (page?btn('search','','search','','Search (/)'):btn('link','','link','','Copy investigation link')+btn('codeId','','copy','','Copy ID')+btn('properties','','menu','compact','Properties'));
 sideToggle().setAttribute('aria-controls','side');updateSidebarState();
 body.classList.toggle('listing',!!page);
 $('content').innerHTML=page?listView():detail();
 $('inspector').innerHTML=properties();
 if(!page){$('note').value=item.draft;$('notes').querySelector('button').disabled=!item.draft.trim()}
 setupResize();
}
function filtered(){return visible(cases,page,filter)}
function listView(){
 const list=filtered();
 if(page==='Inbox'){
  if(!list.length)return '<p class="empty">No reviews waiting.</p>';
  return '<div class="inboxSplit"><div class="inboxList">'+list.map(c=>btn('preview:'+c.id,'<span><strong>'+c.title+'</strong><small>VER-'+c.id+' · '+c.verdict+'</small></span>','branch','inboxRow '+(item===c?'active':''))).join('')+'</div>'+
  '<article class="previewPane"><h1>'+item.title+'</h1><p>'+item.summary+'</p><p>'+item.rule+'</p>'+btn('open:'+item.id,'Open investigation','arrow','primary')+btn('trace','View trace','branch')+'</article></div>'
 }
 if(page==='Repositories')return btn('page:All reviews','meridian / checkout <small>3 investigations</small>','layers','entry');
 if(page==='Views')return ['My reviews','Active','Reviewed'].map(t=>btn('page:'+t,t,'list','entry')).join('');
 const tabs=['Active','Reviewed','Investigations'].map(t=>btn('page:'+t,t==='Investigations'?'All investigations':t,'',page===t?'active':'')).join('');
 return '<div class="tabs">'+tabs+'<span class="push"></span>'+btn('filter',filter==='All'?'':filter,'filter','','Filter by verdict')+btn('density','','settings','','Display options')+'</div>'+
 '<details open class="groupRows '+(compactRows?'dense':'')+'"><summary>'+icon('down')+icon('ok')+page+' <small>'+list.length+'</small></summary>'+
 (list.map((c,i)=>'<div class="record '+(i===selected?'selected':'')+'" data-record="'+c.id+'">'+btn('priority','','priority','','Set priority (P)')+
 btn('open:'+c.id,'<small>VER-'+c.id+'</small>'+icon(c.verdict==='Verified'?'ok':'clock')+'<strong>'+c.title+'</strong><span class="push"></span><small class="chip">'+(c.review||c.verdict)+'</small>','','rowOpen')+
 btn('owner',c.owner==='Alex'?face:icon('person'),'','','Assign (A)')+btn('rowmenu','','more','','More actions')+'</div>').join('')||'<p>No matching reviews.</p>')+'</details>'
}
function properties(){
 const c=item;
 return btn('review',c.review||'Review finding','ok','primary')+
 '<h2>Properties</h2>'+btn('rule',c.verdict,'ok','prop','View evidence (S)')+
 btn('priority',c.priority,'priority','prop','Set priority (P)')+
 btn('owner',(c.owner==='Alex'?face:'')+c.owner,c.owner==='Alex'?'':'person','prop','Assignee (A)')+
 '<h2>Labels</h2>'+btn('label','<span class="dot"></span>'+c.label,'','prop chip','Labels (L)')+
 '<h2>Repository</h2>'+btn('page:Repositories','Checkout','layers','prop')+
 '<h2>Investigation</h2>'+btn('trace','Run 0'+(c.id-142)+' · 12s','play','prop')+
 btn('trace','View trace '+icon('arrow'),'branch','prop','View trace (T)')+'<p class="sub">Local demo · Session only</p>'
}
function detail(){
 const c=item;
 return '<div class="source">'+icon('branch')+'meridian/checkout <i>·</i> PR #'+c.id+'<small class="compact">Demo</small></div><h1>' +c.title+'</h1><p>'+c.summary+' '+btn('rule',c.id===182?'Rule missing':'R7','','inline')+'</p>'+
 '<div class="compact tools">'+btn('review',c.review||'Review finding','','primary')+btn('trace','View trace','branch')+'</div><h2>Code change</h2><div class="code"><div>'+btn('diff','shipping.py','file')+btn('copy','','copy','','Copy diff')+'</div><pre><code><span>17     <em>def</em> free_delivery(total):</span><span class="minus">18  −      return total <mark>&gt;=</mark> 5000</span><span class="plus">18  +      return total <mark>&gt;</mark> 5000</span></code></pre></div>'+
 '<h2>Test results</h2><table><thead><tr><th>Order</th><th>Base</th><th>Head</th><th>Result</th></tr></thead><tbody>'+
 ['49.99','50.00','50.01'].map((n,i)=>{const same=i!==1,v=i?'Free':'Paid',status=same?'Passed':c.id===184?'Failed':c.id===183?'Flaky':'Changed';return '<tr data-act="test:'+i+'"><td>'+btn('test:'+i,'$'+n)+'</td><td>'+v+'</td><td>'+(same?v:c.observed)+'</td><td><span class="result '+(same?'good':'bad')+'">'+icon(same?'ok':c.id===184?'fail':'clock')+status+'</span></td></tr>'}).join('')+
 '</tbody></table><hr><h2>Activity</h2><div class="feed">'+c.events.map(e=>'<div>'+face+'<span>'+escapeText(e)+'</span></div>').join('')+
 btn('rule','Veritas · '+c.verdict+'<small>12 seconds ago</small>','branch')+btn('trace','Run 0'+(c.id-142)+' completed<small>12 seconds ago</small>','play')+'</div>'+
 '<form id="notes">'+icon('chat')+'<textarea id="note" aria-label="Add a comment" maxlength="800" rows="1" placeholder="Add a comment…" required></textarea><button disabled data-tip="Post locally (Ctrl+Enter)" aria-label="Post comment">'+icon('send')+'</button></form>';
}
function pop(title,html,wide=false){
 modal.removeAttribute('style');modal.removeAttribute('data-kind');
 modal.className=wide?'large':'';
 modal.innerHTML='<header><strong id="heading">'+title+'</strong>'+btn('close','','close','','Close (Esc)')+'</header><section id="inside">'+html+'</section>';
 if(!modal.open)modal.showModal();
 (modal.querySelector('input,textarea,select,section button')||modal.querySelector('button')).focus()
}
function menu(title,actions,search=false,kind=''){
 const palette=search&&!kind;
 const head=palette&&!page?'<span class="chip">VER-'+item.id+' · '+item.title+'</span>':'';
 pop(title,head+(search?'<input id="query" aria-label="'+title+'" placeholder="'+(palette?'Type a command or search…':title+'…')+'" autocomplete="off">':'')+'<div id="options"></div>');
 modal.className=palette?'palette':'picker';
 modal.querySelector('header button').tabIndex=-1;
 modal.dataset.kind=kind;
 function draw(q){
  menuActions=actions.filter(([a,t])=>a.startsWith('open:')?match(cases.find(c=>c.id===+a.slice(5)),q):t.toLowerCase().includes(q.toLowerCase()));
  index=0;
  $('options').innerHTML=menuActions.map(([a,t,k,key],i)=>btn(a,t+(key!==undefined?'<kbd>'+key+'</kbd>':''),k,'option '+(!i?'active':''))).join('')||'<p>No matches</p>';
  for(const [i,o] of [...$('options').children].entries()){
   o.onpointermove=()=>{index=i;for(const b of $('options').children)b.classList.toggle('active',b===o)};
  }
 }
 draw('');
 if(!palette)positionPicker()
 if(search)$('query').oninput=e=>draw(e.target.value);
 else modal.querySelector('.option')?.focus({preventScroll:true});
}
function showSubmenu(button,focus=false){
 const field=button.dataset.act;
 if(!Object.hasOwn(choices,field))return;
 modal.querySelector('.submenu')?.remove();
 const sub=document.createElement('div');
 sub.className='submenu';
 sub.dataset.field=field;
 sub.innerHTML=choices[field].map((v,i)=>btn('set:'+field+':'+v,
  v+(field==='priority'?'<kbd>'+i+'</kbd>':''),v===item[field]?'ok':'','option')).join('');
 modal.append(sub);
 const r=button.getBoundingClientRect(),box=modal.getBoundingClientRect();
 const x=box.right+sub.offsetWidth+8<=innerWidth?box.right-2:box.left-sub.offsetWidth+2;
 sub.style.left=Math.max(6,Math.min(innerWidth-sub.offsetWidth-6,x))+'px';
 sub.style.top=Math.max(6,Math.min(r.top-6,innerHeight-sub.offsetHeight-6))+'px';
 if(focus)sub.firstElementChild.focus({preventScroll:true})
}
function actionsForRow(){
 menu('Actions', [['rule','Evidence','ok','S'],['priority','Priority','priority','P'],['owner','Assignee','person','A'],['label','Labels','tag','L'],['trace','View trace','branch','T'],['review','Review finding','reviews','R'],['star',item.star?'Remove favorite':'Favorite','star','Alt F'],['codeId','Copy ID','copy'] ],false,'context');
 const slots=modal.querySelectorAll('#options button');
 let delay;
 for(const b of slots){
  if(Object.hasOwn(choices,b.dataset.act))b.insertAdjacentHTML('beforeend', '<span aria-hidden="true">›</span>');
  b.onpointerenter=()=>{
   clearTimeout(delay);
   delay=setTimeout(()=>{
    if(!b.isConnected||!modal.open||!b.matches(':hover'))return;
    modal.querySelector('.submenu')?.remove();showSubmenu(b)
   },150)
  }
 }
}
function command(search){
 const actions=cases.map(c=>['open:'+c.id,'VER-'+c.id+' · '+c.title,'branch']);
 const commands=[['search','Search workspace','search','/'],['page:Investigations','All investigations','list'],['trace','View trace','branch','T'],['review','Review finding','ok','R'],['priority','Change priority','priority','P'],['owner','Assign reviewer','person','A'],['comment','Add comment','chat'],['star','Toggle favorite','star','F'],['theme','Toggle theme','settings'],['sidebar','Toggle sidebar','menu','Ctrl B'],['help','Keyboard shortcuts','list','?']];
 menu(search?'Search workspace':'Command menu',search?actions:[...commands,...actions],true);
}
function navigate(c,p='',push=true,focusMain=true){
 if(modal.open)modal.close();
 item=c;page=p;selected=0;if(page&&filtered().length)item=filtered()[0];if(body.classList.contains('navOpen'))setDrawer(false,false);
 render();$('middle').scrollTop=0;if(focusMain)$('main').focus({preventScroll:true});
 const hash=p?'view-'+encodeURIComponent(p):'VER-'+item.id;
 if(push&&location.hash!=='#'+hash)location.hash=hash;
}
function route(focusMain=true){
 const key=location.hash.slice(1);
 const p=['My reviews','Inbox','Repositories','Views','All reviews','Active','Reviewed','Investigations'].find(v=>'view-'+encodeURIComponent(v)===key);
 const c=cases.find(c=>'VER-'+c.id===key);
 if(p&&page!==p){filter='All';navigate(item,p,false,focusMain)}
 else if(c&&(c!==item||page))navigate(c,'',true,focusMain);
 else if(!key)navigate(cases[0],'',false,focusMain);
}
async function copy(value){
 try{await navigator.clipboard.writeText(value);notify('Copied')}catch{pop('Copy manually','<textarea readonly>'+escapeText(value)+'</textarea>');modal.querySelector('textarea').select()}
}
function run(a){
 const [action,arg,value]=a.split(':');
 if(modal.open)modal.close();
 if(page&&['review','owner','priority','label','trace','star','rule'].includes(action)){
  if(!filtered().length||['Views','Repositories'].includes(page)){notify('Open a finding first');return}
 }
 if(action!=='sidebar'&&body.classList.contains('navOpen'))setDrawer(false);
 switch(action){
 case 'close':break;
 case 'preview':item=cases.find(c=>c.id===+arg);selected=filtered().indexOf(item);render();$('main').focus({preventScroll:true});break;
 case 'codeId':copy('VER-'+item.id);break;
 case 'rowmenu':actionsForRow();break;
 case 'density':menu('Display options',[['spacing',compactRows?'Comfortable rows':'Compact rows','list']]);break;
 case 'spacing':compactRows=!compactRows;render();break;
 case 'filter':menu('Filter by verdict',['All','Verified','Potential','Inconclusive'].map(v=>['choose:'+v,v,v===filter?'ok':'']));break;
 case 'choose':filter=arg;selected=0;item=filtered()[0]||item;render();break;
 case 'open':navigate(cases.find(c=>c.id===+arg));break;
 case 'page':filter='All';navigate(item,arg);break;
 case 'sidebar':
  if(mobileNav.matches)setDrawer(!body.classList.contains('navOpen'));
  else{
   const restore=$('side').contains(document.activeElement);
   body.classList.toggle('fold');updateSidebarState();
   if(restore&&body.classList.contains('fold'))sideToggle().focus();
  }
  break;
 case 'search':case 'commands':command(action==='search');break;
 case 'unstar':cases.find(c=>c.id===+arg).star=false;render();break;
 case 'star':item.star=!item.star;render();notify(item.star?'Added to favorites':'Removed from favorites');break;
 case 'theme':body.classList.toggle('light');break;
 case 'settings':menu('Workspace settings',[['theme','Switch to '+(body.classList.contains('light')?'dark':'light')+' mode','settings'],['help','Keyboard shortcuts','list'],['about','About this demo','file']]);break;
 case 'about':pop('Local prototype','<p>Three fictional checkout investigations. Notes, decisions and preferences stay in this tab and reset when you reload. No external changes or model calls.</p>');break;
 case 'help':pop('Keyboard shortcuts','<p>Ctrl / ⌘ K　 Commands<br>/　 Search<br>Ctrl / ⌘ B　 Sidebar<br>J / K　 Next / previous finding<br>Space　 Preview selected list item<br>Enter　 Open selection<br>L　 Labels<br>S　 Evidence<br>Alt F　 Favorite<br>A　 Assignee<br>P　 Priority<br>T　 Trace<br>R　 Review<br>Ctrl / ⌘ Enter　 Submit comment<br>Esc　 Close or return to list</p>');break;
 case 'properties':pop('Finding details',properties());break;
 case 'owner':case 'priority':case 'label':
  menu({priority:'Set priority to',owner:'Assign to',label:'Set label'}[action],
   choices[action].map((v,i)=>['set:'+action+':'+v,v,item[action]===v?'ok':action==='owner'?'person':action==='label'?'tag':'priority',action==='priority'?i:undefined]),true,action);break;
 case 'set':if(edit(item,arg,value)){renderEditedRecord();notify('Updated '+arg)}break;
 case 'rule':pop('Evidence · VER-'+item.id,'<h2>'+item.verdict+'</h2><p>'+item.rule+'</p><p>'+item.summary+'</p>'+btn('test:1','Inspect the $50 test','arrow','wide'));break;
 case 'trace':pop('Investigation trace','',true);showTrace($('inside'),item);break;
 case 'review':pop('Review VER-'+item.id,'<p>Record a local decision. Evidence stays unchanged.</p><form id="decision"><select aria-label="Decision"><option>Acknowledge</option><option>Dismiss</option></select><textarea placeholder="Reason for your decision…" aria-label="Reason" maxlength="800" required></textarea><button class="primary">Save decision</button></form>');modal.querySelector('textarea').focus();break;
 case 'test':{
 const i=+arg,base=i?'Free':'Paid',head=i===1?item.observed:base;
 pop('Test details · $'+['49.99','50.00','50.01'][i],'<p>'+item.rule+'</p><p>Base · '+base+' / '+base+'<br>Head · '+(head.includes('/')?head:head+' / '+head)+'</p><p class="sub">Two simulated attempts per revision</p>'+btn('trace','View trace','branch','wide'));break}
 case 'diff':pop('shipping.py · line 18','<p>The comparison now excludes exactly 5,000 cents.</p><div class="code">'+document.querySelector('.code pre').outerHTML+'</div>'+btn('test:1','Inspect boundary test','arrow','wide'));break;
 case 'copy':copy('- return total >= 5000\n+ return total > 5000');break;
 case 'link':copy(caseReference(location.href,item.id));break;
 case 'comment':if(page)navigate(item);$('note').focus();break;
 }
}
function syncSelection(){
 if(!page)return;
 const rows=filtered();selected=Math.max(0,rows.indexOf(item));item=rows[selected]||item
}
function renderEditedRecord(){
 const trigger=document.activeElement.closest('[data-record] [data-act]');
 const action=trigger?.dataset.act;
 syncSelection();render();
 if(page){
  const row=document.querySelector('.record.selected');
  const control=Array.from(row?.querySelectorAll('[data-act]')||[]).find(b=>b.dataset.act===action);
  const target=trigger ? control||row?.querySelector('.rowOpen') : null;
  (target||$('main')).focus()
 }
}
function selectRecord(el){
 const row=el.closest('[data-record]');
 if(!row)return;
 item=cases.find(c=>c.id===+row.dataset.record);
 selected=filtered().indexOf(item);
 document.querySelectorAll('.record').forEach(r=>r.classList.toggle('selected',row===r))
}
document.addEventListener('contextmenu',e=>{
 if(modal.open)return;
 const target=e.target.closest('[data-record],.issueName,#content h1,#side [data-act^="open:"]');
 if(!target)return;
 e.preventDefault();
 if(target.closest('#side')){anchor=target.getBoundingClientRect();menu('Favorite',[['open:'+target.dataset.act.split(':')[1],'Open investigation','branch'],['unstar:'+target.dataset.act.split(':')[1],'Remove favorite','star']]);return}
 selectRecord(target);
 anchor={left:e.clientX,top:e.clientY,bottom:e.clientY};
 actionsForRow()
});
document.addEventListener('click',e=>{
 if(!modal.open){selectRecord(e.target);anchor=e.target.closest('button')?.getBoundingClientRect()}

 const b=e.target.closest('[data-act]');
 if(b)run(b.dataset.act);
 else if(e.target===modal&&!modal.querySelector('form')&&(!modal.matches(':hover')||e.clientX<modal.offsetLeft||e.clientY<modal.offsetTop||e.clientX>modal.offsetLeft+modal.offsetWidth||e.clientY>modal.offsetTop+modal.offsetHeight))modal.close()
});
document.addEventListener('input',e=>{if(e.target.id==='note'){item.draft=e.target.value;$('notes').querySelector('button').disabled=!item.draft.trim()}});
document.addEventListener('submit',e=>{
 e.preventDefault();
 const form=e.target,t=form.querySelector('textarea');
 if(!t.value.trim()){t.setCustomValidity('Enter text before saving.');t.reportValidity();t.oninput=()=>t.setCustomValidity('');return}
 if(edit(item,form.id==='notes'?'comment':form.querySelector('select').value,t.value)){
  if(form.id==='notes')item.draft='';
  if(modal.open)modal.close();
  renderEditedRecord();notify('Saved in this demo');
  if(form.id==='notes')$('note').focus()
 }
});
document.addEventListener('keydown',e=>{
 const k=e.key.toLowerCase(),ctrl=e.ctrlKey||e.metaKey;
 if(modal.open){
  if(modal.dataset.kind==='priority'&&/^[0-4]$/.test(k)){
   e.preventDefault();run('set:priority:'+choices.priority[+k]);return
  }
  if(modal.dataset.kind==='context'){
   const sub=modal.querySelector('.submenu');
   if(sub&&['arrowleft','escape'].includes(k)){
    e.preventDefault();sub.remove();$('options').children[index]?.focus();return
   }
   if(sub&&sub.contains(e.target)&&['arrowdown','arrowup'].includes(k)){
    e.preventDefault();const items=[...sub.children];
    items[(items.indexOf(e.target)+(k==='arrowdown'?1:-1)+items.length)%items.length].focus();return
   }
   if(k==='arrowright'){e.preventDefault();showSubmenu($('options').children[index],true);return}
   if(sub&&sub.dataset.field==='priority'&&/^[0-4]$/.test(k)){e.preventDefault();run('set:priority:'+choices.priority[+k]);return}
   const action=menuActions.find(a=>a[3]?.toLowerCase()===k);
   if(action){e.preventDefault();run(action[0]);return}
  }
  if($('options')&&menuActions.length){
   if(k==='arrowdown'||k==='arrowup'){
    e.preventDefault();index=(index+(k==='arrowdown'?1:-1)+menuActions.length)%menuActions.length;
    const opts=modal.querySelectorAll('.option');
    opts.forEach((o,i)=>o.classList.toggle('active',i===index));
    opts[index].scrollIntoView({block:'nearest'});if(e.target.id!=='query')opts[index].focus({preventScroll:true})
   }else if(k==='enter'&&e.target.id==='query'){e.preventDefault();run(menuActions[index][0])}
  }
  return
 }
 if(e.target.matches('textarea,select,input')){
  if(ctrl&&k==='enter'){e.preventDefault();e.target.form?.requestSubmit()}return
 }
 selectRecord(e.target);
 if(ctrl&&e.shiftKey&&k==='c'&&!page){e.preventDefault();run('link');return}
 if(e.altKey&&k==='f'){e.preventDefault();run('star');return}
 if(e.altKey)return;
 anchor=document.querySelector('.record.selected, #inspector [data-act="'+({p:'priority',a:'owner',l:'label'}[k]||'none')+'"]')?.getBoundingClientRect();
 const a=ctrl?({k:'commands',b:'sidebar'})[k]:({'/':'search','?':'help',l:'label',s:'rule',f:'star',r:'review',a:'owner',p:'priority',t:'trace'})[k];
 if(a){e.preventDefault();run(a);return}
 if(ctrl)return;
 if(k==='escape'){if(body.classList.contains('navOpen'))setDrawer(false);else if(!page)navigate(item,'Investigations');return}
 const list=page?filtered():cases;
 if(!list.length||['Views','Repositories'].includes(page))return;
 if(e.target.closest('summary'))return;
 if(k==='j'||k==='k'||(page&&['arrowdown','arrowup'].includes(k))){
  e.preventDefault();selected=((page?selected:cases.indexOf(item))+(k==='j'||k==='arrowdown'?1:-1)+list.length)%list.length;
  if(page){item=list[selected];render();$('main').focus({preventScroll:true});document.querySelector('.record.selected')?.scrollIntoView({block:'nearest'})}else navigate(list[selected]);
 }else if(page&&(e.target===$('main')||e.target===body)){
  if(k==='enter')navigate(list[selected]);
  if(k===' '){e.preventDefault();const c=list[selected];pop('VER-'+c.id,'<h2>'+c.title+'</h2><p>'+c.summary+'</p>'+btn('open:'+c.id,'Open investigation','','primary'))}
 }
});
$('skip').addEventListener('click',e=>{
 e.preventDefault();$('middle').scrollTop=0;$('main').focus({preventScroll:true});
});
window.addEventListener('hashchange',()=>route());render();if(location.hash)route(false);

// One delayed hint across all workspace controls.
const hint=$('hint');
let hintTimer;
function hideHint(){clearTimeout(hintTimer);hint.hidden=true}
function showHint(target){
 hideHint();
 if(!target||modal.open)return;
 hintTimer=setTimeout(()=>{
  if(!target.isConnected||modal.open)return;
  const r=target.getBoundingClientRect();
  hint.textContent=target.dataset.tip;
  hint.hidden=false;
  const p=placeMenu({left:r.left+(r.width-hint.offsetWidth)/2,top:r.top,bottom:r.bottom},hint.offsetWidth,hint.offsetHeight,innerWidth,innerHeight);
  hint.style.left=p.left+'px';hint.style.top=p.top+'px'
 },430)
}
document.addEventListener('pointerover',e=>{
 if(e.target.closest('[data-tip]')!==e.relatedTarget?.closest?.('[data-tip]'))showHint(e.target.closest('[data-tip]'))
});
document.addEventListener('focusin',e=>{if(e.target.matches(':focus-visible'))showHint(e.target.closest('[data-tip]'))});
for(const event of ['pointerdown','scroll','keydown','focusout','contextmenu'])document.addEventListener(event,hideHint,true);
window.addEventListener('blur',hideHint);
function positionPicker(){
 if(!anchor||(anchor.width===0&&anchor.height===0))return;
 const pos=placeMenu(anchor,modal.offsetWidth,modal.offsetHeight,innerWidth,innerHeight);
 modal.style.cssText='margin:0;left:'+pos.left+'px;top:'+pos.top+'px'
}
window.addEventListener('resize',()=>{
 hideHint();
 if(modal.matches('.picker[open]')){
  modal.querySelector('.submenu')?.remove();
  positionPicker()
 }
});
