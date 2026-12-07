/* Morning view card: overnight global cues for the Options (window.MV_FOR='opt') and Commodities ('com') pages. */
(function(){
  var RAW='https://raw.githubusercontent.com/bharatwajkrish-source/nse-scanner/main/morning.json';
  var FOR=window.MV_FOR||'opt';
  function f(x,d){return x==null?'-':Number(x).toLocaleString('en-IN',{maximumFractionDigits:d==null?2:d})}
  function draw(el,j){
    var it=(j.items||[]).filter(function(x){return (x.use||[]).indexOf(FOR)>-1});
    if(!it.length){el.innerHTML='<b>Morning view</b><div class="mut">No data yet. Run the "Morning view" workflow.</div>';return}
    var groups={},order=[];it.forEach(function(x){if(!groups[x.group]){groups[x.group]=[];order.push(x.group)}groups[x.group].push(x)});
    var mood='';
    if(FOR==='opt'){var g=it.filter(function(x){return x.group==='Global markets'&&x.chg!=null}),gift=it.filter(function(x){return x.label==='GIFT Nifty'&&x.chg!=null})[0];
      if(g.length){var a=g.reduce(function(s,x){return s+x.chg},0)/g.length;mood='Global markets: '+(a>0.3?'positive':a<-0.3?'negative':'mixed')+' ('+(a>=0?'+':'')+a.toFixed(2)+'% average)'}
      if(gift)mood+=(mood?' · ':'')+'GIFT Nifty '+(gift.chg>=0?'suggests a gap up':'suggests a gap down')+' ('+(gift.chg>=0?'+':'')+gift.chg.toFixed(2)+'% vs previous close)'}
    var h='<b>Morning view</b> <span class="mut">· overnight cues, updated '+(j.now_ist||'')+'</span>'+(mood?'<div style="margin:6px 0;font-weight:600">'+mood+'</div>':'');
    order.forEach(function(gn){h+='<div class="mut" style="margin-top:8px;font-size:12px">'+gn+'</div><div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:6px;margin-top:4px">'+
      groups[gn].map(function(x){var up=x.chg>=0;return '<div style="border:1px solid var(--bd);border-radius:10px;padding:6px 8px"><div class="mut" style="font-size:12px">'+x.label+'</div><div><b>'+f(x.price)+'</b> <span class="'+(x.chg==null?'':up?'up':'dn')+'">'+(x.chg==null?'':(up?'+':'')+x.chg.toFixed(2)+'%')+'</span></div><div class="mut" style="font-size:11px">'+(x.time||'')+'</div></div>'}).join('')+'</div>'});
    var w=(j.warnings||[]).filter(function(s){return FOR==='opt'?/GIFT|VIX|Fyers/.test(s):/Fyers/.test(s)&&false});
    if(w.length)h+='<div class="mut" style="margin-top:8px;font-size:12px">'+w.join(' · ')+'</div>';
    el.innerHTML=h}
  function load(){var el=document.getElementById('mv');if(!el)return;
    fetch(RAW+'?t='+Date.now()).then(function(r){return r.json()}).then(function(j){draw(el,j)}).catch(function(){el.innerHTML='<b>Morning view</b><div class="mut">No data yet. Run the "Morning view" workflow once.</div>'})}
  document.addEventListener('DOMContentLoaded',function(){var app=document.getElementById('app');if(app&&!document.getElementById('mv')){var d=document.createElement('div');d.className='card';d.id='mv';app.parentNode.insertBefore(d,app)}load();setInterval(load,300000)});
})();
