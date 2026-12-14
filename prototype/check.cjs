// Local browser test, embed the exact standalone file in isolated responsive frames.
const fs=require('node:fs');
const html=fs.readFileSync(__dirname+'/Veritas-Workspace.html','utf8');
const smoke=`<script>
function check(ok,label){if(!ok)throw Error(label); parent.postMessage(label,'*')}
const click=a=>document.querySelector('[data-act="'+a+'"]').click();
const key=(key,ctrlKey=false)=>document.activeElement.dispatchEvent(new KeyboardEvent('keydown',{key,ctrlKey,bubbles:true}));
try{
 check(document.documentElement.scrollWidth===document.documentElement.clientWidth,'Width '+window.innerWidth);
 if(window.innerWidth<500){
 check(document.activeElement===document.body,'Initial focus');
 $('skip').focus();$('skip').click();check(document.activeElement===$('main')&&!location.hash,'Skip to main');
 click('sidebar');check(body.classList.contains('navOpen')&&$('workspace').inert&&$('side').contains(document.activeElement),'Nav');
 click('page:Active');
 for(const group of ['Checkout','Your teams']){
  click('sidebar');
  const section=[...$('side').querySelectorAll('details')].find(d=>d.dataset.section===group);
  section.open=false;key('Escape');click('sidebar');
  check($('side').contains(document.activeElement)&&document.activeElement.getClientRects().length>0,'Visible focus in collapsed '+group);
  section.open=true;key('Escape');
 }
 click('sidebar');
 click('page:Investigations');check(!$('workspace').inert&&document.activeElement===$('main'),'Drawer navigation');key('j');key(' ');check(modal.open,'Peek');click('close');key('Enter');check(item.id===183,'Open');
 key('/');$('query').value='ver184';$('query').dispatchEvent(new Event('input'));key('Enter');check(item.id===184,'Search');
 click('properties');click('priority');click('set:priority:High');check(item.priority==='High','Priority');
 click('comment');$('note').value='<img src=x>';key('Enter',true);check(document.querySelector('.feed').textContent.includes('<img')&&!document.querySelector('img'),'Escape comment');
 click('review');$('decision').querySelector('textarea').value='Reviewed';$('decision').requestSubmit();check(item.review==='Acknowledged'&&item.verdict==='Verified','Review');
 click('test:1');check($('inside').textContent.includes('Paid'),'Test detail');click('close');
 key('k',true);check(modal.open,'Commands');click('close');run('theme');
 }else{
 key('t');check(document.querySelectorAll('.vtNode').length===4,'Graph');
 const toggle=document.querySelector('.vtActions button');toggle.click();check(toggle.textContent==='Pause','Replay');toggle.click();
 const slider=document.querySelector('input[type=range]');slider.value=7;slider.dispatchEvent(new Event('input'));check(document.querySelector('.vtDetail').textContent.includes('Running'),'Seek');
 document.querySelectorAll('.vtNode')[1].click();check(document.querySelector('.vtDetail').textContent.includes('Orders'),'Rule');
 }
 if(window.innerWidth===320)matchMedia('(max-width: 820px)').addEventListener('change',e=>{
  const toggle=document.querySelector('#top [data-act=sidebar]');
  if(e.matches)check(toggle.getAttribute('aria-expanded')==='false'&&document.activeElement===toggle,'Collapsed after crossing 820');
  else{
   check(toggle.getAttribute('aria-expanded')==='true','Expanded after crossing 820');
   $('side').querySelector('button').focus();
  }
 });
 check($('main').scrollWidth===$('main').clientWidth,'No overflow '+window.innerWidth)
}catch(e){parent.postMessage('FAIL '+e.message,'*')}
</script>`;
const src=html.replace('</body>',smoke+'</body>').replaceAll('&','&amp;').replaceAll('"','&quot;');
fs.writeFileSync('responsive-check.html','<style>body{margin:0;display:flex}iframe{border:none;flex:none;height:940px}pre{white-space:pre-wrap}</style><script>onmessage=e=>{document.querySelector("pre").textContent+=e.data+"\\n";const frame=document.querySelector("iframe");if(e.source===frame.contentWindow){if(e.data==="No overflow 320")frame.width=900;if(e.data==="Expanded after crossing 820")frame.width=320}}</script><pre style="width:150px"></pre>'+[320,768].map(w=>'<iframe width="'+w+'" srcdoc="'+src+'"></iframe>').join(''));
