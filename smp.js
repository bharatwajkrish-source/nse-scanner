/* SMP SCANNERS - app bar + bottom menu, shared by all pages */
(function(){
  var f=(location.pathname.split('/').pop()||'index.html').toLowerCase(),
      P=[['index.html','Stocks','<svg viewBox="0 0 24 24"><path d="M3 17l5-5 4 4 8-9"/><path d="M15 7h5v5"/></svg>'],
         ['options.html','Options','<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="8"/><path d="M12 7v5l3 2"/></svg>'],
         ['commodities.html','Commodities','<svg viewBox="0 0 24 24"><path d="M12 3l7 4v6c0 4-3 6-7 8-4-2-7-4-7-8V7z"/></svg>'],
         ['guide.html','Guide','<svg viewBox="0 0 24 24"><path d="M5 4h10a4 4 0 014 4v12H9a4 4 0 01-4-4z"/><path d="M9 8h6M9 12h6"/></svg>']];
  if(f===''||f==='/')f='index.html';
  var fp=f==='mcxoptions.html'?'commodities.html':f;
  var sub={'index.html':'Stock scanner','options.html':'Option helper','commodities.html':'Commodity helper','mcxoptions.html':'Commodity options','guide.html':'Guide'}[f]||'';
  function go(){
    if(document.querySelector('.smp-bar'))return;
    var bar=document.createElement('header');bar.className='smp-bar';
    bar.innerHTML='<img src="icon-192.png" alt=""><div class="t"><b>SMP SCANNERS</b><span>'+sub+'</span></div><nav class="smp-top">'+
      P.map(function(p){return '<a href="'+p[0]+'"'+(p[0]===fp?' class="on"':'')+'>'+p[1]+'</a>'}).join('')+'</nav>';
    document.body.insertBefore(bar,document.body.firstChild);
    var bot=document.createElement('nav');bot.className='smp-bot';
    bot.innerHTML=P.map(function(p){return '<a href="'+p[0]+'"'+(p[0]===fp?' class="on"':'')+'>'+p[2]+p[1]+'</a>'}).join('');
    document.body.appendChild(bot);
  }
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',go);else go();
})();
