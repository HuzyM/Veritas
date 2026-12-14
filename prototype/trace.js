function traceFrame(item, time) {
  const events = [
    ['Investigator', 0, 2, 'Reading the change', 'Selected for review · ' + item.title],
    ['Rule check', 2, 5, 'Looking up expected behavior', item.rule || 'No requirement available'],
    ['Test runner', 2, 10, 'Comparing both revisions', item.observed || 'No result available'],
    ['Evidence', 10, 12, 'Comparing results with the rule', item.verdict]
  ];
  return events.map(([name, start, end, task, result]) => {
    const waiting = time < start, done = time >= end;
    return {name, start, end, status: waiting ? 'Waiting' : done ? 'Done' : 'Running',
      detail: waiting ? 'Waiting for upstream steps.' : done ? result : task + '…'};
  });
}

function showTrace(host, item) {
  const dialog = host.closest('dialog');
  host.replaceChildren();
  function add(parent, tag, text = '', cls = '') {
    const el = document.createElement(tag);
    if (tag === 'button') el.type = 'button';
    el.className = cls;
    el.textContent = text;
    parent.append(el);
    return el;
  }
  const root = add(host, 'section', '', 'vtReplay');
  add(root, 'style', `
.vtReplay{container-type:inline-size;min-width:0;color:var(--text);font-size:13px;line-height:1.5}
.vtReplay .vtCaption,.vtReplay .vtActions{display:flex;align-items:center;gap:10px;flex-wrap:wrap;color:var(--muted);font-size:12px}
.vtReplay .vtCaption{justify-content:space-between;margin:0 0 14px}
.vtReplay .vtMap{display:grid;grid-template-columns:1fr 9% 1fr 9% 1fr;align-items:center;row-gap:14px;padding:22px 3%;border:1px solid var(--line);border-radius:10px;background:radial-gradient(circle,var(--line) .7px,transparent .9px) 0 0/14px 14px,var(--bg)}
.vtReplay button{color:inherit;cursor:pointer;font:inherit;background:var(--panel);border-radius:7px;border:1px solid var(--line);padding:7px 10px;min-height:32px;justify-content:center}
.vtReplay button:hover{background:var(--hover)}
.vtReplay :focus-visible{outline:2px solid var(--accent);outline-offset:3px}
.vtReplay .vtNode{display:grid;gap:3px;justify-content:stretch;text-align:left;min-width:0;padding:12px;position:relative}
.vtReplay .vtNode[aria-pressed=true]{border-color:var(--accent);box-shadow:0 0 0 2px color-mix(in srgb,var(--accent) 15%,transparent)}
.vtReplay .vtNode[data-state=Running] strong{color:var(--accent)}
.vtReplay .vtNode strong{font-weight:550;font-size:13px;white-space:normal}
.vtReplay .vtNode small{color:var(--muted);font-size:11px}
.vtReplay .vtNode i{position:absolute;bottom:0;left:5%;height:2px;border-radius:1px;background:var(--accent)}
.vtReplay .vtLink{position:relative;align-self:stretch;grid-row:1/3;color:var(--muted)}
.vtReplay .vtLink:before,.vtReplay .vtLink:after{content:'';display:block;position:absolute}
.vtReplay .vtLink:before{top:50%;left:0;width:44%;border-top:1px solid}
.vtReplay .vtLink:after{top:22%;bottom:22%;left:44%;right:0;border:1px solid;border-right:0;border-radius:9px 0 0 9px}
.vtReplay .vtLink:last-child{transform:scaleX(-1)}
.vtReplay .vtActions{margin:14px 0;flex-wrap:nowrap;gap:12px;font-variant-numeric:tabular-nums}
.vtReplay .vtActions button{min-width:70px;color:var(--text)}
.vtReplay .vtActions input{accent-color:var(--accent);flex:1;min-width:0;width:0;height:24px;cursor:pointer;margin:0}
.vtReplay .vtDetail{border-top:1px solid var(--line);padding:16px 0 4px;overflow-wrap:anywhere}
.vtReplay .vtDetail p{margin:5px 0;white-space:pre-wrap;color:var(--muted)}
@container(max-width:515px){
.vtReplay .vtMap{grid-template-columns:1fr 1fr;gap:10px;padding:12px}
.vtReplay .vtNode{grid-area:auto!important;padding:8px;align-self:stretch}
.vtReplay .vtNode:first-child,.vtReplay .vtNode:nth-child(4){grid-column:1/3!important}
.vtReplay .vtLink{display:none}
.vtReplay .vtActions{gap:6px}
}`);
  const caption = add(root, 'div', '', 'vtCaption');
  add(caption,'span','VER-' + item.id + ' · Simulated trace');
  add(caption,'span','Select a step to inspect it');
  const map = add(root,'div','','vtMap');
  const nodes = ['1/1/3/2','1/3','2/3','1/5/3/6'].map((area, index) => {
    const button = add(map,'button','','vtNode');
    button.style.gridArea = area;
    const title = add(button,'strong'), status = add(button,'small'), progress = add(button,'i');
    button.onclick = () => { selected = index; render(); };
    return {button,title,status,progress};
  });
  for (const col of [2,4]) add(map,'div','','vtLink').style.gridColumn = col;
  const bar = add(root,'div','','vtActions');
  const toggle = add(bar,'button','Replay');
  const slider = add(bar,'input');
  Object.assign(slider,{type:'range',min:0,max:12,step:0.1,value:12});
  slider.setAttribute('aria-label','Trace position in seconds');
  const clock = add(bar,'span');
  const detail = add(root,'div','','vtDetail');
  detail.setAttribute('aria-live','polite');
  const title = add(detail,'strong'), text = add(detail,'p');
  let selected = 3, timer = null;
  const setText = (el,value) => {if (el.textContent !== value) el.textContent = value;};
  function render() {
    const time = slider.valueAsNumber;
    const steps = traceFrame(item,time);
    steps.forEach((step,i) => {
      const node = nodes[i];
      setText(node.title,step.name);
      setText(node.status,step.status + ' · ' + step.start + '–' + step.end + 's');
      node.button.dataset.state = step.status;
      node.button.setAttribute('aria-pressed',String(i === selected));
      node.progress.style.width = (step.status === 'Running' ? 90*(time-step.start)/(step.end-step.start) : 0) + '%';
    });
    setText(toggle,timer !== null ? 'Pause' : time === 12 ? 'Replay' : 'Play');
    setText(clock,time.toFixed(1) + ' / 12s');
    setText(title,steps[selected].name + ' · ' + steps[selected].status);
    setText(text,steps[selected].detail);
  }
  function pause() { clearInterval(timer); timer = null; }
  function seek(time) {
    slider.value = time;
    selected = time < 2 ? 0 : time < 5 ? 1 : time < 10 ? 2 : 3;
    render();
  }
  slider.oninput = () => { pause(); seek(slider.valueAsNumber); };
  toggle.onclick = () => {
    if (timer !== null) {pause(); render(); return;}
    const initial = slider.valueAsNumber === 12 ? 0 : slider.valueAsNumber;
    const start = performance.now();
    timer = setInterval(() => {
      if (!root.isConnected || (dialog && !dialog.open)) {pause();return;}
      const time = Math.min(12,initial + (performance.now()-start)/1000);
      if (time >= 12) pause();
      const was = slider.valueAsNumber;
      slider.value = time;
      if ([2,5,10].some(boundary=>was < boundary && slider.valueAsNumber >= boundary)) seek(time);
      else render();
    }, 100);
    seek(initial);
  };
  dialog?.addEventListener('close',pause,{once:true});
  render();
}

