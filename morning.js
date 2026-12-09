/* Morning view card: overnight global cues for the Options (window.MV_FOR='opt') and Commodities ('com') pages. */
(function(){
  var RAW='https://raw.githubusercontent.com/bharatwajkrish-source/nse-scanner/main/morning.json';
  var FOR=window.MV_FOR||'opt';
  function f(x,d){return x==null?'-':Number(x).toLocaleString('en-IN',{maximumFractionDigits:d==null?2:d})}
  var OPT='https://raw.githubusercontent.com/bharatwajkrish-source/nse-scanner/main/options.json',NC=null;
  function today(){var d=new Date(Date.now()+19800000);return d.toISOString().slice(0,10)}
  function gget(){try{var o=JSON.parse(localStorage.getItem('giftman')||'{}');return o.d===today()?o:null}catch(e){return null}}
  function gset(v){try{localStorage.setItem('giftman',JSON.stringify({d:today(),v:v,t:new Date(Date.now()+19800000).toISOString().slice(11,16)}))}catch(e){}}
  function gclr(){try{localStorage.removeItem('giftman')}catch(e){}}
  function draw(el,j){var ut=String(j.now_ist||'').slice(12,17);
    var MO={Jan:0,Feb:1,Mar:2,Apr:3,May:4,Jun:5,Jul:6,Aug:7,Sep:8,Oct:9,Nov:10,Dec:11},ns=String(j.now_ist||'').match(/(\d+)\/(\d+)\/(\d+), (\d+):(\d+)/),nowM=ns?Date.UTC(+ns[3],+ns[2]-1,+ns[1],+ns[4],+ns[5]):null;
    function tl(x){var t=x.time||'';if(x.group==='India'&&/ 05:30$/.test(t))return ut>='09:15'&&ut<='15:30'?'live, read '+ut:'close';
      var q=t.match(/^(\d+) (\w+) (\d+):(\d+)$/);if(!q||nowM==null||MO[q[2]]==null)return t;
      var tm=Date.UTC(+ns[3],MO[q[2]],+q[1],+q[3],+q[4]),d=(nowM-tm)/60000;if(d<0)d+=0;return d<=45?'live · '+q[3]+':'+q[4]:'closed · last '+t}
    var it=(j.items||[]).filter(function(x){return (x.use||[]).indexOf(FOR)>-1});
    if(!it.length){el.innerHTML='<b>Morning view</b><div class="mut">No data yet. Run the "Morning view" workflow.</div>';return}
    var groups={},order=[];it.forEach(function(x){if(!groups[x.group]){groups[x.group]=[];order.push(x.group)}groups[x.group].push(x)});
    var mood='';
    if(FOR==='opt'){var g=it.filter(function(x){return /^(US|European|Asian) markets$|^Global markets$/.test(x.group)&&x.chg!=null}),gift=it.filter(function(x){return x.label==='GIFT Nifty'&&x.chg!=null})[0];
      if(g.length){var a=g.reduce(function(s,x){return s+x.chg},0)/g.length;mood='Global markets: '+(a>0.3?'positive':a<-0.3?'negative':'mixed')+' ('+(a>=0?'+':'')+a.toFixed(2)+'% average)';var rg=function(n){var h=g.filter(function(x){return x.group===n});return h.length?h.reduce(function(s,x){return s+x.chg},0)/h.length:null},ps=[['US','US markets'],['Europe','European markets'],['Asia','Asian markets']].map(function(q){var v=rg(q[1]);return v==null?'':q[0]+' '+(v>=0?'+':'')+v.toFixed(2)+'%'}).filter(Boolean);if(ps.length)mood+=' ('+ps.join(', ')+')'}
      var gm=gget();
      if(!gift&&gm&&NC){gift={label:'GIFT Nifty',chg:(gm.v/NC-1)*100,price:gm.v,time:'typed '+gm.t,man:1};it=it.concat([Object.assign({group:'India'},gift)]);groups['India']=groups['India']||(order.push('India'),[]);groups['India'].push(gift)}
      if(gift)mood+=(mood?' · ':'')+'GIFT Nifty '+(gift.chg>=0?'suggests a gap up':'suggests a gap down')+' ('+(gift.chg>=0?'+':'')+gift.chg.toFixed(2)+'% vs previous close)'}
    var h='<b>Morning view</b> <span class="mut">· overnight cues, updated '+(j.now_ist||'')+'</span>'+(mood?'<div style="margin:6px 0;font-weight:600">'+mood+'</div>':'');
    order.forEach(function(gn){h+='<div class="mut" style="margin-top:8px;font-size:12px">'+gn+'</div><div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:6px;margin-top:4px">'+
      groups[gn].map(function(x){var up=x.chg>=0;return '<div style="border:1px solid var(--bd);border-radius:10px;padding:6px 8px"><div class="mut" style="font-size:12px">'+x.label+'</div><div><b>'+f(x.price)+'</b> <span class="'+(x.chg==null?'':up?'up':'dn')+'">'+(x.chg==null?'':(up?'+':'')+x.chg.toFixed(2)+'%')+'</span></div><div class="mut" style="font-size:11px">'+tl(x)+'</div></div>'}).join('')+'</div>'});
    var w=(j.warnings||[]).filter(function(s){return FOR==='opt'?/GIFT|VIX|Fyers/.test(s):/Fyers/.test(s)&&false});
    if(FOR==='opt'&&!it.some(function(x){return x.label==='GIFT Nifty'&&!x.man})){var gm2=gget();
      h+='<div style="margin-top:8px;font-size:13px">GIFT Nifty (type once, from TradingView): <input id="gin" type="number" step="0.05" inputmode="decimal" placeholder="e.g. 25900" value="'+(gm2?gm2.v:'')+'" style="width:110px;padding:4px"> <button id="gok" type="button">Save</button>'+(gm2?' <button id="gcl" type="button">Clear</button>':'')+(NC?'<span class="mut"> &nbsp;Nifty last close '+f(NC)+'</span>':'')+'</div>'}
    if(w.length)h+='<div class="mut" style="margin-top:8px;font-size:12px">'+w.join(' · ')+'</div>';
    el.innerHTML=h;
    var ok=document.getElementById('gok'),cl=document.getElementById('gcl');
    if(ok)ok.onclick=function(){var v=parseFloat(document.getElementById('gin').value);if(v>0){gset(v);draw(el,j)}};
    if(cl)cl.onclick=function(){gclr();draw(el,j)}}
  function load(){var el=document.getElementById('mv');if(!el)return;
    var pn=FOR==='opt'?fetch(OPT+'?t='+Date.now()).then(function(r){return r.json()}).then(function(o){var n=(o.indices||[]).filter(function(x){return x.key==='NIFTY'})[0];if(n)NC=n.stale?n.spot:n.prev}).catch(function(){}):Promise.resolve();
    pn.then(function(){return fetch(RAW+'?t='+Date.now())}).then(function(r){return r.json()}).then(function(j){draw(el,j)}).catch(function(){el.innerHTML='<b>Morning view</b><div class="mut">No data yet. Run the "Morning view" workflow once.</div>'})}
  document.addEventListener('DOMContentLoaded',function(){var app=document.getElementById('app');if(app&&!document.getElementById('mv')){var d=document.createElement('div');d.className='card';d.id='mv';app.parentNode.insertBefore(d,app)}load();setInterval(load,300000)});
})();
