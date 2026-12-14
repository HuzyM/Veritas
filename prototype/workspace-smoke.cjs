const fs=require('node:fs');
const html=fs.readFileSync(__dirname+'/Veritas-Workspace.html','utf8');
const script=`<script>
const assertView=(v,t)=>{if(!v)throw Error(t);parent.postMessage('PASS '+t,'*')};
const go=a=>document.querySelector('[data-act="'+a+'"]').click();
const press=(key,ctrlKey=false)=>document.activeElement.dispatchEvent(new KeyboardEvent('keydown',{key,ctrlKey,bubbles:true}));
window.addEventListener("load",()=>setTimeout(()=>{try{
 go('page:Investigations');
 press('j');press('p');press('4');press(' ');
 assertView(modal.open&&$('heading').textContent==='VER-183','Preview after keyboard priority');
 modal.close();press('k');
 const summary=document.querySelector('.groupRows summary');
 summary.focus();press(' ');assertView(!modal.open,'Group shortcut isolation');
 let row=document.querySelectorAll('.record')[1];
 row.querySelector('.rowOpen').focus();press('p');press('2');
 assertView(cases[1].priority==='High'&&cases[0].priority==='Medium','Focused row priority');
 row=document.querySelectorAll('.record')[1];
 assertView(document.activeElement===row.querySelector('.rowOpen'),'Focused row restored');
 press('p');press('4');
 row=document.querySelectorAll('.record')[1];
 row.dispatchEvent(new MouseEvent('contextmenu',{clientX:innerWidth-12,clientY:innerHeight-12,bubbles:true}));
 assertView(modal.open&&modal.offsetLeft+modal.offsetWidth<=innerWidth&&modal.offsetTop+modal.offsetHeight<=innerHeight,'Edge placement');
 press('ArrowDown');press('ArrowRight');assertView(!!document.querySelector('.submenu'),'Nested priority');
 press('ArrowLeft');press('p');press('2');assertView(cases[1].priority==='High'&&cases[0].priority==='Medium','Row priority');
 go('filter');go('choose:Verified');assertView(document.querySelectorAll('.record').length===1,'Verdict filter');
 go('page:Inbox');assertView(document.querySelectorAll('.inboxRow').length===3,'Inbox');
 go('preview:183');assertView(document.querySelector('.previewPane h1').textContent===cases[1].title,'Selection');
 go('page:Investigations');press('Enter');
 $('middle').scrollTop=180;press('j');assertView($('middle').scrollTop===0,'Next finding scroll');
 for(const id of ['resize-nav','resize-props']){
 const h=$(id),n=h.getAttribute('aria-valuenow');h.focus();press('ArrowRight');assertView(n!==h.getAttribute('aria-valuenow'),id);press('Enter')
 }
 go('priority');assertView(modal.dataset.kind==='priority'&&modal.offsetWidth===238,'Picker width');press('3');
 press('k',true);assertView(modal.offsetWidth===720,'Palette width');go('close');
 go('page:Investigations');
 setTimeout(()=>{document.querySelector('.record').dispatchEvent(new MouseEvent('contextmenu',{clientX:455,clientY:160,bubbles:true}));setTimeout(()=>parent.postMessage(modal.open?'PASS Context retained '+[modal.offsetLeft,modal.offsetTop,modal.offsetWidth,modal.offsetHeight,getComputedStyle(modal).opacity]:'FAIL Menu closed','*'),100)},200)
}catch(e){parent.postMessage('FAIL '+e.message,'*')}
},70));</script>`;
const src=html.replace('</body>',script+'</body>').replaceAll('&','&amp;').replaceAll('"','&quot;');
fs.writeFileSync('workspace-smoke.html','<meta charset=utf-8><style>body{margin:0}iframe{border:none;width:100%;height:100vh}pre{position:fixed;bottom:0;right:0;color:white;background:#222;padding:10px}</style><script>onmessage=e=>document.querySelector("pre").textContent+=e.data+"\\n"</script><pre></pre><iframe srcdoc="'+src+'"></iframe>');

