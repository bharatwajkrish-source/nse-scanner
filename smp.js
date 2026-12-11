/* SMP SCANNERS - app bar + bottom menu, shared by all pages */
(function(){
  var f=(location.pathname.split('/').pop()||'index.html').toLowerCase(),
      P=[['index.html','Stocks','<svg viewBox="0 0 24 24"><path d="M3 17l5-5 4 4 8-9"/><path d="M15 7h5v5"/></svg>'],
         ['options.html','Options','<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="8"/><path d="M12 7v5l3 2"/></svg>'],
         ['commodities.html','Commodities','<svg viewBox="0 0 24 24"><path d="M12 3l7 4v6c0 4-3 6-7 8-4-2-7-4-7-8V7z"/></svg>'],
         ['portfolio.html','Portfolio','<svg viewBox="0 0 24 24"><path d="M4 8h16v11H4z"/><path d="M9 8V5h6v3"/><path d="M4 13h16"/></svg>'],
         ['guide.html','Guide','<svg viewBox="0 0 24 24"><path d="M5 4h10a4 4 0 014 4v12H9a4 4 0 01-4-4z"/><path d="M9 8h6M9 12h6"/></svg>']];
  if(f===''||f==='/')f='index.html';
  var fp=f==='mcxoptions.html'?'commodities.html':f;
  var sub={'index.html':'Stock scanner','options.html':'Option helper','commodities.html':'Commodity helper','mcxoptions.html':'Commodity options','portfolio.html':'Portfolio','guide.html':'Guide'}[f]||'';
  function go(){
    if(document.querySelector('.smp-bar'))return;
    var bar=document.createElement('header');bar.className='smp-bar';
    bar.innerHTML='<img src="icon-192.png" alt=""><div class="t"><b>SMP SCANNERS</b><span>'+sub+'</span></div><nav class="smp-top">'+
      P.map(function(p){return '<a href="'+p[0]+'"'+(p[0]===fp?' class="on"':'')+'>'+p[1]+'</a>'}).join('')+'</nav>'+(fp==='portfolio.html'?'':'<a class="smp-pf" href="portfolio.html">Portfolio</a>');
    if(!document.getElementById('smp-pf-css')){var st=document.createElement('style');st.id='smp-pf-css';st.textContent='.smp-pf{color:#fff;text-decoration:none;font-weight:700;font-size:13px;padding:7px 12px;border-radius:999px;background:rgba(255,255,255,.2);white-space:nowrap}@media (min-width:820px){.smp-pf{display:none}}';document.head.appendChild(st)}
    document.body.insertBefore(bar,document.body.firstChild);
    var bot=document.createElement('nav');bot.className='smp-bot';
    bot.innerHTML=P.map(function(p){return '<a href="'+p[0]+'"'+(p[0]===fp?' class="on"':'')+'>'+p[2]+p[1]+'</a>'}).join('');
    document.body.appendChild(bot);
  }
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',go);else go();
})();

/* Table -> image: adds a "Share image" button above every table (all pages). */
(function(){
  var CSS='.smp-img{display:flex;justify-content:flex-end;margin:4px 0 2px}.smp-img button{font:600 12px system-ui,sans-serif;padding:5px 10px;border-radius:14px;border:1px solid var(--bd,#cbd5e1);background:var(--card,#fff);color:var(--pri,#1d4ed8);cursor:pointer}.smp-img button:active{opacity:.6}';
  function css(){if(document.getElementById('smp-img-css'))return;var s=document.createElement('style');s.id='smp-img-css';s.textContent=CSS;document.head.appendChild(s)}
  function bgOf(el){while(el&&el.nodeType===1){var b=getComputedStyle(el).backgroundColor;if(b&&b!=='transparent'&&!/rgba\(.*,\s*0\)$/.test(b))return b;el=el.parentElement}return getComputedStyle(document.body).backgroundColor||'#fff'}
  function titleOf(t){
    if(t.dataset&&t.dataset.shareTitle)return t.dataset.shareTitle;
    var c=t.closest('.card')||t.parentElement,h=c&&c.querySelector('h1,h2,h3,h4');
    if(!h){var e=t.closest('.tw')||t;while(e&&!h){var p=e.previousElementSibling;while(p&&!h){h=/^H[1-4]$/.test(p.tagName)?p:p.querySelector&&p.querySelector('h1,h2,h3,h4');p=p.previousElementSibling}e=e.parentElement;if(e===document.body)break}}
    return (h?h.textContent:document.title||'Table').replace(/\s+/g,' ').trim();
  }
  function draw(t){
    var tr=t.getBoundingClientRect(),cells=[].slice.call(t.querySelectorAll('th,td')),hid=[];
    cells.forEach(function(c){var tx=c.textContent.trim().toLowerCase();if(c.tagName==='TH'&&(tx==='chart'||tx==='')){var r=c.getBoundingClientRect();if(r.width>0&&c.colSpan===1)hid.push({x0:r.left-tr.left,w:r.width})}});
    function sx(x){var d=0;hid.forEach(function(h){d+=Math.max(0,Math.min(x-h.x0,h.w))});return x-d}
    function hidden(x){return hid.some(function(h){return x>h.x0&&x<h.x0+h.w})}
    var xl=null;try{if(t.dataset&&t.dataset.shareLines&&window[t.dataset.shareLines])xl=window[t.dataset.shareLines]()}catch(e){xl=null}
    xl=xl||[];var XH=xl.length?xl.length*24+14:0;
    var W=Math.ceil(sx(tr.width)),PAD=14,HEAD=50,FOOT=26,H=Math.ceil(tr.height);
    var sc=Math.min(2,16000/(H+HEAD+FOOT+XH),16000/(W+PAD*2));
    var cv=document.createElement('canvas');cv.width=Math.round((W+PAD*2)*sc);cv.height=Math.round((H+HEAD+FOOT+XH)*sc);
    var x=cv.getContext('2d');x.scale(sc,sc);
    var bg=bgOf(t.closest('.card')||t.parentElement),fg=getComputedStyle(document.body).color,mut='#64748b';
    x.fillStyle=bg;x.fillRect(0,0,cv.width,cv.height);
    x.textBaseline='middle';x.fillStyle=fg;x.font='700 17px system-ui,sans-serif';x.textAlign='left';
    x.fillText(titleOf(t).slice(0,70),PAD,22);
    x.fillStyle=mut;x.font='12px system-ui,sans-serif';
    x.fillText(new Date().toLocaleString('en-IN',{day:'2-digit',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit'}),PAD,40);
    var oy=HEAD,ox=PAD;
    cells.forEach(function(c){
      var r=c.getBoundingClientRect(),cs=getComputedStyle(c);if(!r.width)return;
      var l=sx(r.left-tr.left),rr=sx(r.right-tr.left),tp=r.top-tr.top;
      var b=cs.backgroundColor;if(b&&!/rgba\(.*,\s*0\)$/.test(b)&&b!=='transparent'){x.fillStyle=b;x.fillRect(ox+l,oy+tp,rr-l,r.height)}
      else{var rb=getComputedStyle(c.parentElement).backgroundColor;if(rb&&!/rgba\(.*,\s*0\)$/.test(rb)&&rb!=='transparent'){x.fillStyle=rb;x.fillRect(ox+l,oy+tp,rr-l,r.height)}}
      if(parseFloat(cs.borderBottomWidth)>0){x.fillStyle=cs.borderBottomColor;x.fillRect(ox+l,oy+tp+r.height-1,rr-l,1)}
      var w=document.createTreeWalker(c,NodeFilter.SHOW_TEXT,null),n;
      while((n=w.nextNode())){
        var pe=n.parentElement;if(!pe||pe.closest('button,select,input,textarea,svg,script,style'))continue;
        var ps=getComputedStyle(pe),tu=ps.textTransform==='uppercase',re=/\S+/g,m,v=n.nodeValue;
        x.font=ps.fontStyle+' '+ps.fontWeight+' '+ps.fontSize+' '+ps.fontFamily;x.fillStyle=ps.color;
        while((m=re.exec(v))){
          var g=document.createRange();g.setStart(n,m.index);g.setEnd(n,m.index+m[0].length);
          var q=g.getClientRects()[0];if(!q||!q.width)continue;
          var qx=q.left-tr.left;if(hidden(qx+q.width/2))continue;
          x.fillText(tu?m[0].toUpperCase():m[0],ox+sx(qx),oy+(q.top-tr.top)+q.height/2);
        }
      }
    });
    xl.forEach(function(l,i){x.textAlign='left';x.fillStyle=l.c||fg;x.font=(l.b?'700 ':'')+'15px system-ui,sans-serif';x.fillText(l.t,PAD,HEAD+H+20+i*24)});
    x.fillStyle=mut;x.font='11px system-ui,sans-serif';x.textAlign='left';x.fillText('SMP SCANNERS',PAD,HEAD+H+XH+14);
    return cv;
  }
  function share(t,btn){
    var o=btn.textContent;btn.textContent='Making…';
    setTimeout(function(){
      try{
        var cv=null;try{if(t.dataset&&t.dataset.shareFn&&window[t.dataset.shareFn])cv=window[t.dataset.shareFn]()}catch(e){cv=null}
        cv=cv||draw(t);
        cv.toBlob(function(bl){
          btn.textContent=o;if(!bl){alert('Could not make the image');return}
          var name='smp-table-'+new Date().toISOString().slice(0,16).replace(/[-:T]/g,'')+'.png',f;
          try{f=new File([bl],name,{type:'image/png'})}catch(e){f=null}
          if(f&&navigator.canShare&&navigator.canShare({files:[f]})){navigator.share({files:[f],title:'SMP SCANNERS'}).catch(function(){})}
          else{var a=document.createElement('a');a.href=URL.createObjectURL(bl);a.download=name;document.body.appendChild(a);a.click();setTimeout(function(){a.remove();URL.revokeObjectURL(a.href)},2000)}
        },'image/png');
      }catch(e){btn.textContent=o;alert('Image failed: '+e.message)}
    },30);
  }
  var tm=0;
  function scan(){
    css();
    [].forEach.call(document.querySelectorAll('table'),function(t){
      if(t.closest('.smp-img'))return;
      var w=t.closest('.tw')||t,p=w.previousElementSibling,vis=t.offsetParent!==null&&t.rows.length>1;
      var has=p&&p.classList&&p.classList.contains('smp-img');
      if(vis&&!has){var d=document.createElement('div');d.className='smp-img';var b=document.createElement('button');b.type='button';b.textContent='📷 Share image';b.onclick=function(){share(t,b)};d.appendChild(b);w.parentNode.insertBefore(d,w)}
      else if(!vis&&has)p.remove();
    });
  }
  function later(){clearTimeout(tm);tm=setTimeout(scan,500)}
  window.smpTableImage=draw;
  function init(){scan();new MutationObserver(later).observe(document.body,{childList:true,subtree:true,attributes:true,attributeFilter:['style','class','hidden']})}
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',init);else init();
})();
