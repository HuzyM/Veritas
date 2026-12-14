function setupResize() {
  if (!document.getElementById('resize-style')) {
    const style = document.createElement('style');
    style.id = 'resize-style';
    style.textContent = `
      #shell, #inspector { position:relative }
      .splitter { position:absolute; top:0; bottom:0; width:8px; touch-action:none;
        cursor:col-resize; user-select:none; z-index:2; outline:none }
      #resize-nav { left:calc(var(--nav-width,244px) - 4px) }
      #resize-props { left:0 }
      .splitter::after { content:""; position:absolute; inset:0 3px; border-radius:2px;
        background:var(--accent); opacity:0; transition:opacity 120ms 140ms }
      #resize-props::after { inset:0 auto 0 0; width:2px }
      .splitter:hover::after { opacity:.55 }
      .splitter:focus-visible::after,.splitter:active::after { opacity:1; transition-delay:0ms }
      .fold #resize-nav,.listing #resize-props { display:none }
      @media(max-width:820px){ #resize-nav{display:none} }
      @media(max-width:1090px){ #resize-props{display:none} }
    `;
    document.head.append(style);
  }

  function attach(name, target, label, min, max, initial, direction) {
    const id = 'resize-' + name;
    if (document.getElementById(id)) return;
    const handle = document.createElement('div');
    handle.className = 'splitter';
    handle.id = id;
    handle.tabIndex = 0;
    handle.title = 'Drag to resize · Double-click to reset';
    handle.setAttribute('role','separator');
    handle.setAttribute('aria-orientation','vertical');
    handle.setAttribute('aria-label',label);
    handle.setAttribute('aria-controls',name === 'nav' ? 'side' : target);
    handle.setAttribute('aria-valuemin',min);
    handle.setAttribute('aria-valuemax',max);
    const property = '--' + name + '-width';
    const style = document.body.style;
    let width, drag;
    function setWidth(value) {
      width = Math.max(min,Math.min(max,Math.round(value)));
      style.setProperty(property,width+'px');
      handle.setAttribute('aria-valuenow',width);
      handle.setAttribute('aria-valuetext',width+' pixels');
    }
    setWidth(parseFloat(style.getPropertyValue(property)) || initial);
    handle.ondblclick = () => setWidth(initial);
    handle.onkeydown = e => {
      const step = direction * (e.shiftKey ? 32 : 8);
      const next = {ArrowLeft:width-step,ArrowRight:width+step,Home:min,End:max,Enter:initial};
      if (!Object.hasOwn(next,e.key)) return;
      e.preventDefault();
      e.stopPropagation();
      setWidth(next[e.key]);
    };
    handle.onpointerdown = e => {
      if (e.button !== 0 || drag) return;
      e.preventDefault();
      handle.setPointerCapture(e.pointerId);
      drag = {id:e.pointerId,x:e.clientX,width};
    };
    handle.onpointermove = e => {
      if (drag && drag.id === e.pointerId) setWidth(drag.width+direction*(e.clientX-drag.x));
    };
    handle.onpointerup = handle.onpointercancel = e => {
      if (drag && drag.id === e.pointerId) {
        drag = null;
        handle.releasePointerCapture(e.pointerId);
      }
    };
    handle.onlostpointercapture = () => { drag = null; };
    document.getElementById(target).append(handle);
  }
  attach('nav','shell','Sidebar width',196,360,244,1);
  attach('props','inspector','Properties width',230,380,300,-1);
}
