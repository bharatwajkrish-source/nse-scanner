/* Morning view card: overnight global cues for the Options (window.MV_FOR='opt') and Commodities ('com') pages. */
(function(){
  var RAW='https://raw.githubusercontent.com/bharatwajkrish-source/nse-scanner/data/morning.json';
  var FOR=window.MV_FOR||'opt';
  function f(x,d){return x==null?'-':Number(x).toLocaleString('en-IN',{maximumFractionDigits:d==null?2:d})}
  var OPT='https://raw.githubusercontent.com/bharatwajkrish-source/nse-scanner/data/options.json',NC=null,NI=null,
      COMJ='https://raw.githubusercontent.com/bharatwajkrish-source/nse-scanner/data/commodities.json',CM=null,CMH=null,NIH=null,NIA=null;
  function today(){var d=new Date(Date.now()+19800000);return d.toISOString().slice(0,10)}
  function gget(){try{var o=JSON.parse(localStorage.getItem('giftman')||'{}');return o.d===today()?o:null}catch(e){return null}}
  function gset(v){try{localStorage.setItem('giftman',JSON.stringify({d:today(),v:v,t:new Date(Date.now()+19800000).toISOString().slice(11,16)}))}catch(e){}}
  function gclr(){try{localStorage.removeItem('giftman')}catch(e){}}
  function draw(el,j){var ut=String(j.now_ist||'').slice(12,17);
    var MO={Jan:0,Feb:1,Mar:2,Apr:3,May:4,Jun:5,Jul:6,Aug:7,Sep:8,Oct:9,Nov:10,Dec:11},ns=String(j.now_ist||'').match(/(\d+)\/(\d+)\/(\d+), (\d+):(\d+)/),nowM=ns?Date.UTC(+ns[3],+ns[2]-1,+ns[1],+ns[4],+ns[5]):null;
    function tl(x){var t=x.time||'';if(x.group==='India'&&/ 05:30$/.test(t))return ut>='09:15'&&ut<='15:30'?'live, read '+ut:'close';
      var q=t.match(/^(\d+) (\w+) (\d+):(\d+)$/);if(!q||nowM==null||MO[q[2]]==null)return t;
      var tm=Date.UTC(+ns[3],MO[q[2]],+q[1],+q[3],+q[4]),d=(nowM-tm)/60000,wd=new Date(nowM).getUTCDay(),wk=wd>0&&wd<6,hm=q[3]+':'+q[4];
      // Nifty / Bank Nifty from NSE's site: the reading time is when we asked, so go by NSE's trading hours (9:15-3:30 pm, Monday-Friday)
      if(x.group==='India'&&x.label!=='GIFT Nifty'&&/^NSE website$/.test(x.symbol||''))return wk&&ut>='09:15'&&ut<='15:30'?'live · '+hm:'closed · market shut at 3:30 pm'+(wk&&ut>'15:30'?'':' (opens 9:15 am)');
      // GIFT Nifty: live only while its price keeps changing (NSE's site lags 5-10 min); closed in its 3:40-4:35 pm break and 2:45-6:30 am
      if(x.label==='GIFT Nifty'){var brk=(ut>='15:40'&&ut<'16:35')||(ut>='02:45'&&ut<'06:30');return !brk&&d<=20?'live · '+hm:'closed · last '+t}
      return d<=45?'live · '+hm:'closed · last '+t}
    var it=(j.items||[]).filter(function(x){return (x.use||[]).indexOf(FOR)>-1});
    if(!it.length){el.innerHTML='<b>Morning view</b><div class="mut">No data yet. Run the "Morning view" workflow.</div>';return}
    var groups={},order=[];it.forEach(function(x){if(!groups[x.group]){groups[x.group]=[];order.push(x.group)}groups[x.group].push(x)});
    var mood='';
    if(FOR==='opt'){var g=it.filter(function(x){return /^(US|European|Asian) markets$|^Global markets$/.test(x.group)&&x.chg!=null}),gift=it.filter(function(x){return x.label==='GIFT Nifty'&&x.chg!=null})[0];
      if(g.length){var a=g.reduce(function(s,x){return s+x.chg},0)/g.length;mood='Global markets: '+(a>0.3?'positive':a<-0.3?'negative':'mixed')+' ('+(a>=0?'+':'')+a.toFixed(2)+'% average)';var rg=function(n){var h=g.filter(function(x){return x.group===n});return h.length?h.reduce(function(s,x){return s+x.chg},0)/h.length:null},ps=[['US','US markets'],['Europe','European markets'],['Asia','Asian markets']].map(function(q){var v=rg(q[1]);return v==null?'':q[0]+' '+(v>=0?'+':'')+v.toFixed(2)+'%'}).filter(Boolean);if(ps.length)mood+=' ('+ps.join(', ')+')'}
      var gm=gget();
      if(!gift&&gm&&NC){gift={label:'GIFT Nifty',chg:(gm.v/NC-1)*100,price:gm.v,time:'typed '+gm.t,man:1};it=it.concat([Object.assign({group:'India'},gift)]);groups['India']=groups['India']||(order.push('India'),[]);groups['India'].push(gift)}
      if(gift)mood+=(mood?' · ':'')+'GIFT Nifty '+(gift.chg>=0?'suggests a gap up':'suggests a gap down')+' ('+(gift.chg>=0?'+':'')+gift.chg.toFixed(2)+'% vs previous close)';
      window.SMPgiftGap=gift?{chg:gift.chg,price:gift.price}:null;try{if(window.SMPdirRefresh)SMPdirRefresh()}catch(e){}}
    var h='<b>Morning view</b> <span class="mut">· overnight cues, updated '+(j.now_ist||'')+'</span>'+(mood?'<div style="margin:4px 0;font-weight:600;font-size:13px">'+mood+'</div>':'');
    // compact layout: one row per group (group name, then small chips); a green dot = live, grey = market closed (hover/tap shows the time)
    h+='<div style="margin-top:4px">';
    order.forEach(function(gn){h+='<div class="mvr" style="display:flex;align-items:baseline;gap:4px;flex-wrap:wrap;margin-top:3px;font-size:12px"><span class="mut mvl" style="font-size:11px">'+gn.replace(' (international)','').replace(' markets','')+'</span>'+
      groups[gn].map(function(x){var up=x.chg>=0,t=tl(x),lv=/^live/.test(t);return '<span class="mvc" title="'+t+'" style="border:1px solid var(--bd);border-radius:6px;white-space:nowrap"><span style="color:'+(lv?'#0a7a3d':'#999')+'">●</span> '+x.label.replace(' (COMEX)','').replace(/ \((UK|Germany|France|Japan|HK|Korea|China|Australia)\)/,'')+' <b>'+f(x.price)+(x.bp!=null?'%':'')+'</b> <span class="'+(x.chg==null?'':(x.bp!=null?x.bp<=0:/VIX/.test(x.label)?!up:up)?'up':'dn')+'">'+(x.bp!=null?(x.bp>=0?'+':'')+x.bp.toFixed(1)+' bp':x.chg==null?'':(up?'+':'')+x.chg.toFixed(2)+'%'+(ptsOf(x)?' ('+ptsOf(x)+')':''))+'</span></span>'}).join('')+'</div>'});
    var xr=[];if(FOR==='opt'&&j.fii&&j.fii.fii!=null)xr.push('<b>FII / DII</b> ('+(j.fii.date||'last day')+'): FII <span class="'+(j.fii.fii>=0?'up':'dn')+'">'+(j.fii.fii>=0?'+':'')+f(j.fii.fii,0)+' cr</span>'+(j.fii.dii!=null?' · DII <span class="'+(j.fii.dii>=0?'up':'dn')+'">'+(j.fii.dii>=0?'+':'')+f(j.fii.dii,0)+' cr</span>':''));
    if(FOR==='opt'&&j.preopen)xr.push('<b>Pre-open</b> ('+j.preopen.time+'): Nifty 50 stocks <span class="up">'+j.preopen.up+' up</span> / <span class="dn">'+j.preopen.down+' down</span>');
    var evs=(j.events||[]).filter(function(e){return FOR==='opt'||/Fed/.test(e)});   // commodities pages: only the Fed matters (not Nifty / Sensex expiries)
    if(evs.length)xr.push('<b>Events</b>: '+evs.join(' · '));
    if(xr.length)h+='<div style="font-size:12px;margin-top:5px">'+xr.join('<br>')+'</div>';
    h+='<div class="mut" style="font-size:10px;margin-top:3px"><span style="color:#0a7a3d">●</span> live &nbsp;<span style="color:#999">●</span> closed (last price) · tap a box for its time</div></div>';
    var w=(j.warnings||[]).filter(function(s){return FOR==='opt'?/GIFT|VIX|Fyers/.test(s):/Fyers/.test(s)&&false});
    if(FOR==='opt'&&!it.some(function(x){return x.label==='GIFT Nifty'&&!x.man})){var gm2=gget();
      h+='<div style="margin-top:8px;font-size:13px"><b>GIFT Nifty not received right now</b> (it pauses about 3:40–4:35 pm and returns by itself). <span class="mut">Optional: type the price from TradingView to use it now:</span> <input id="gin" type="number" step="0.05" inputmode="decimal" placeholder="e.g. 25900" value="'+(gm2?gm2.v:'')+'" style="width:110px;padding:4px"> <button id="gok" type="button">Save</button>'+(gm2?' <button id="gcl" type="button">Clear</button>':'')+(NC?'<span class="mut"> &nbsp;Nifty last close '+f(NC)+'</span>':'')+'</div>'}
    // plain words instead of the raw Fyers reply; GIFT Nifty is never in Fyers, so its 'not found' note is not shown
    w=w.filter(function(s){return !/^GIFT Nifty: none/.test(s)}).map(function(s){return /valid token|code.*-15|token expired/i.test(s)?'Fyers token was not accepted at '+ut+' (old or expired), so India VIX is from Yahoo. It clears on the next Morning view run after you update FYERS_TOKEN.':s});
    if(w.length)h+='<div class="mut" style="margin-top:6px;font-size:11px">'+w.join(' · ')+'</div>';
    LAST={j:j,it:it,groups:groups,order:order,mood:mood};
    h+='<div style="margin-top:10px;display:flex;gap:8px;flex-wrap:wrap"><button id="mvimg" type="button">📷 Share image</button><button id="mvan" type="button">📝 Analysis</button></div>'+(SHOWAN?anHtml(it,j):'');
    el.innerHTML=h;
    var bi=document.getElementById('mvimg'),ba=document.getElementById('mvan');
    if(bi)bi.onclick=function(){shareImg(j,it,groups,order,mood)};
    if(ba)ba.onclick=function(){SHOWAN=!SHOWAN;draw(el,j)};var bs=document.getElementById('mvanimg');if(bs)bs.onclick=shareAn;
    var ok=document.getElementById('gok'),cl=document.getElementById('gcl');
    if(ok)ok.onclick=function(){var v=parseFloat(document.getElementById('gin').value);if(v>0){gset(v);draw(el,j)}};
    if(cl)cl.onclick=function(){gclr();draw(el,j)}}

  var PAGE=window.MV_PAGE||(FOR==='opt'?'opt':'com'),SHOWAN=false,LAST=null;
  function pct(x){return (x>=0?'+':'')+x.toFixed(2)+'%'}
  // the same move in points (price minus previous close), e.g. +59.0; none for bond yields (shown in bp)
  function ptsOf(x){if(x.bp!=null||x.price==null||x.prev==null)return '';var d=x.price-x.prev,a=Math.abs(x.price),k=a>=1000?1:a>=10?2:3;return (d>=0?'+':'−')+Math.abs(d).toLocaleString('en-IN',{minimumFractionDigits:k,maximumFractionDigits:k})}
  function avg(a){return a.length?a.reduce(function(s,x){return s+x.chg},0)/a.length:null}
  function tone(a){return a==null?'':a>1?'strongly positive':a>0.3?'positive':a<-1?'strongly negative':a<-0.3?'negative':'mixed/flat'}
  function analyse(it,J){J=J||(LAST&&LAST.j)||{};var LV=null,L=[],by=function(l){return it.filter(function(x){return x.label===l&&x.chg!=null})[0]},
    grp=function(g){return it.filter(function(x){return x.group===g&&x.chg!=null})};
    var us=avg(grp('US markets')),eu=avg(grp('European markets')),as=avg(grp('Asian markets')),all=avg(it.filter(function(x){return /^(US|European|Asian) markets$/.test(x.group)&&x.chg!=null}));
    var esf=by('S&P 500 futures'),nqf=by('Nasdaq futures'),tny=it.filter(function(x){return x.label==='US 10-yr yield'&&x.bp!=null})[0],uvix=by('US VIX (fear)'),jpy=by('USD / JPY'),bnk=by('Bank Nifty')||by('Bank Nifty pre-open'),fut=avg([esf,nqf].filter(Boolean)),FII=J.fii&&J.fii.fii!=null?J.fii:null,EV=(J.events||[]).filter(function(e){return FOR==='opt'||/Fed/.test(e)});
    var gift=by('GIFT Nifty'),vix=by('India VIX'),brent=by('Brent crude'),usd=by('USD / INR'),dxy=by('Dollar index'),gold=by('Gold (COMEX)'),sil=by('Silver (COMEX)'),wti=by('WTI crude'),ng=by('Natural gas'),cu=by('Copper');

    if(PAGE!=='mcx'&&PAGE!=='com'&&NI&&!NI.stale&&NI.spot!=null&&NI.prev){var lc=(NI.spot/NI.prev-1)*100,lt=[];LV={lc:lc,vw:NI.vwap?NI.spot>=NI.vwap:null};
      lt.push('RIGHT NOW (Nifty '+f(NI.spot)+', '+pct(lc)+' vs yesterday, data till '+(NI.lastbar||'')+'): '+(lc>0.3?'**trading higher**':lc<-0.3?'**trading lower**':'**flat-ish**')+'.');
      if(NI.vwap)lt.push('Nifty is **'+(NI.spot>=NI.vwap?'above':'below')+' its day average** (VWAP '+f(NI.vwap)+'), '+(NI.spot>=NI.vwap?'**buyers in control.**':'**sellers in control.**'));
      if(NI.orh!=null&&NI.orl!=null)lt.push(NI.spot>NI.orh?'It is above the opening range high ('+f(NI.orh)+'): **breakout up.**':NI.spot<NI.orl?'It is below the opening range low ('+f(NI.orl)+'): **breakdown.**':'It is inside the opening range ('+f(NI.orl)+' to '+f(NI.orh)+'): **no breakout yet.**');
      var BY=NI.buyers;if(BY&&BY.score!=null){LV.by=BY.score;lt.push('**Buyers vs sellers: '+BY.score+'/100, '+BY.label.toLowerCase()+'** ('+[BY.vol?'volume '+BY.vol.pct+'% buying in the last 30 min':'',BY.breadth?BY.breadth.up+' of 50 stocks up':'',BY.oi&&BY.oi.pcr!=null?'put-call ratio '+BY.oi.pcr:''].filter(Boolean).join(', ')+')'+(BY.score>=60?': **dips are likely to be bought.**':BY.score<=40?': **rises are likely to be sold.**':': **no side in control yet.**'))}
      if(NI.depth6&&NI.depth6.line){var D6=NI.depth6;lt.push('**Option depth:** ATM Call book '+(D6.call!=null?Math.round(D6.call)+'% buy':'n/a')+' vs Put '+(D6.put!=null?Math.round(D6.put)+'% buy':'n/a')+(D6.bias==='bullish'?': **more demand on calls \u2192 bullish lean.**':D6.bias==='bearish'?': **more demand on puts \u2192 bearish lean.**':': **balanced, no clear lean.**'))}
      if(gift)lt.push('Overnight signal was '+pct(gift.chg)+' (GIFT Nifty); the market is now '+((gift.chg<0)===(lc<0)?'moving the same way as expected.':'moving against that signal.'));
      if(NI.vwap)lt=lt.concat(readLines({name:'Nifty',px:NI.spot,vwap:NI.vwap,orh:NI.orh,orl:NI.orl,sc:BY&&BY.score},NIH,PAGE==='stk'?'Buy side':'Calls side',PAGE==='stk'?'Sell side':'Puts side'));
      L=lt.concat(L)}
    if(PAGE!=='mcx'&&PAGE!=='com'){
      if(all!=null)L.push('Global cues are '+tone(all)+' ('+pct(all)+' average).'+(us!=null?' US '+pct(us)+'.':'')+(eu!=null?' Europe '+pct(eu)+'.':'')+(as!=null?' Asia '+pct(as)+'.':''));
      if(gift){L.push('GIFT Nifty '+pct(gift.chg)+' vs previous close, so a **'+(Math.abs(gift.chg)<0.2?'flat':gift.chg>0?'gap-up':'gap-down')+' opening** is likely'+(gift.price?' (around '+f(gift.price)+')':'')+'.')}
      else L.push('GIFT Nifty is not available. Type it in the box if you want the gap estimate.');
      if(vix){var v=vix.price;L.push('India VIX '+f(v)+' ('+pct(vix.chg)+'): '+(v<13?'low, option premiums are cheap and moves can be small.':v<16?'moderate, normal conditions.':v<20?'elevated, expect wider swings and costlier options.':'high, expect big swings. Keep size small.'))}
      if(brent)L.push('Brent crude '+f(brent.price)+' ('+pct(brent.chg)+'): '+(brent.chg>1.5?'rising oil is negative for India (OMCs, paints, aviation).':brent.chg<-1.5?'falling oil helps India (OMCs, paints, aviation) .':'no big oil pressure.'));
      if(usd)L.push('USD/INR '+f(usd.price)+' ('+pct(usd.chg)+'): '+(usd.chg>0.3?'rupee weaker, IT/pharma exporters gain, FII selling risk.':usd.chg<-0.3?'rupee stronger, supportive for FIIs.':'rupee steady.'));
      if(dxy&&Math.abs(dxy.chg)>0.4)L.push('Dollar index '+pct(dxy.chg)+': '+(dxy.chg>0?'strong dollar usually pulls FII money out of emerging markets.':'weak dollar is supportive for emerging markets.'));
      // typical range for today from India VIX (VIX is a yearly % move; one day is about VIX / 16)
      if(vix&&NC){var mv=NC*vix.price/100/Math.sqrt(252);L.push('India VIX '+f(vix.price)+' suggests a typical Nifty move of about ±'+f(mv,0)+' points today ('+f(NC-mv,0)+' to '+f(NC+mv,0)+' around yesterday\'s close '+f(NC,0)+'). A move beyond that is unusually big.')}
      if(fut!=null)L.push('US futures now '+pct(fut)+' (trading through our morning): '+(fut>0.4?'US mood has improved since its close.':fut<-0.4?'US mood has worsened since its close, a warning for the open.':'no big change since the US close.'));
      if(tny)L.push('US 10-year yield '+tny.price.toFixed(2)+'% ('+(tny.bp>=0?'+':'')+tny.bp.toFixed(1)+' bp): '+(tny.bp>=5?'rising fast, foreign funds tend to pull money out of India.':tny.bp<=-5?'falling, supportive for Indian shares.':'steady.'));
      if(uvix)L.push('US VIX (fear gauge) '+f(uvix.price)+' ('+pct(uvix.chg)+'): '+(uvix.price>25?'global fear is high, expect nervous trading.':uvix.chg>10?'jumped, global fear is rising.':uvix.price>20?'elevated, global investors are nervous.':uvix.price<16?'calm.':'normal.'));
      if(jpy&&Math.abs(jpy.chg)>0.8)L.push('Yen '+(jpy.chg<0?'jumped':'fell')+' (USD/JPY '+pct(jpy.chg)+'): '+(jpy.chg<0?'a sharp yen rise has triggered global sell-offs before; be careful.':'a weaker yen is usually calm for markets.'));
      if(FII)L.push('FII '+(FII.fii>=0?'bought':'sold')+' ₹'+f(Math.abs(FII.fii),0)+' cr'+(FII.dii!=null?', DII '+(FII.dii>=0?'bought':'sold')+' ₹'+f(Math.abs(FII.dii),0)+' cr':'')+' ('+(FII.date||'last day')+'): '+(FII.fii<-2000?'heavy foreign selling, the biggest reason for falling days.':FII.fii<0?'foreign selling.':FII.fii>2000?'strong foreign buying, supportive.':'foreign buying.')+(FII.dii!=null&&FII.fii<0&&FII.dii>Math.abs(FII.fii)?' Local funds absorbed it.':''));
      if(J.preopen)L.push('Pre-open ('+J.preopen.time+'): '+J.preopen.up+' of the Nifty 50 stocks indicated up, '+J.preopen.down+' down: '+(J.preopen.up>=J.preopen.down+15?'a broad positive open.':J.preopen.down>=J.preopen.up+15?'a broad negative open.':'a mixed open.'));
      if(bnk&&bnk.chg!=null)L.push('Bank Nifty '+f(bnk.price)+' ('+pct(bnk.chg)+'): banks are about a third of Nifty'+(Math.abs(bnk.chg)>0.5?', so this move matters for the index.':'.'));
      if(EV.length)L.push('Events: '+EV.join('; ')+'. Moves can be bigger than usual, so trade smaller.');
      // fall-risk check: the usual reasons for a falling day, counted on today's figures
      var rk=[],ck=0,chk=function(on,txt,avail){if(!avail)return;ck++;if(on)rk.push(txt)};
      chk(FII&&FII.fii<-1000,'FIIs sold',!!FII);
      chk(usd&&usd.chg>0.3,'rupee weaker',!!usd);
      chk(tny&&tny.bp>=5,'US yields up',!!tny);
      chk(brent&&brent.chg>2,'crude up',!!brent);
      chk((us!=null&&us<-0.7)||(fut!=null&&fut<-0.5),'US down',us!=null||fut!=null);
      chk(as!=null&&as<-0.7,'Asia down',as!=null);
      chk((vix&&vix.chg>5)||(uvix&&uvix.chg>10),'fear gauges up',!!(vix||uvix));
      chk(jpy&&jpy.chg<-0.8,'yen jumped',!!jpy);
      chk(EV.some(function(e){return /Fed|RBI|Budget/.test(e)}),'big event',true);
      if(ck)L.push('**Fall risk: '+rk.length+' of '+ck+' warning signs on today**'+(rk.length?' ('+rk.join(', ')+')':'')+(rk.length>=4?'. **High risk of a weak day:** keep positions small and stops tight.':rk.length>=2?'. **Some risk:** be careful with fresh buying.':'. **Low risk.**'));
      if(gold&&gold.chg!=null&&all!=null){if(gold.chg>0.7&&all<0)L.push('Gold is up '+pct(gold.chg)+' while share markets are down: a risk-off mood, so be careful with fresh calls.');else if(gold.chg<-0.7&&all>0.3)L.push('Gold is down '+pct(gold.chg)+' while share markets are up: a risk-on mood.')}
      if(sil&&sil.chg!=null&&Math.abs(sil.chg)>1.5)L.push('Silver moved '+pct(sil.chg)+' overnight: a big move for metals.');
      // scorecard of the overnight cues
      var up=0,dn=0,note=function(v,good,bad){if(v==null)return;if(v>good)up++;else if(v<bad)dn++};
      if(all!=null)note(all,0.3,-0.3);if(fut!=null)note(fut,0.3,-0.3);if(FII)note(FII.fii,500,-500);if(tny)note(-tny.bp,4,-4);if(gift&&gift.chg!=null)note(gift.chg,0.2,-0.2);if(brent&&brent.chg!=null)note(-brent.chg,1.5,-1.5);if(usd&&usd.chg!=null)note(-usd.chg,0.3,-0.3);if(dxy&&dxy.chg!=null)note(-dxy.chg,0.4,-0.4);if(vix&&vix.chg!=null)note(-vix.chg,5,-5);
      if(up+dn)L.push('Scorecard: '+up+' overnight cue'+(up===1?'':'s')+' point up, '+dn+' point down'+(up>dn+1?' (**mostly positive**).':dn>up+1?' (**mostly negative**).':' (**mixed**).'));
      var bias=0;if(LV){bias=(LV.lc>0.3?1:LV.lc<-0.3?-1:0)+(LV.vw==null?0:LV.vw?1:-1)+(LV.by==null?0:LV.by>=60?1:LV.by<=40?-1:0)}else{if(all!=null)bias+=all>0.3?1:all<-0.3?-1:0;if(gift)bias+=gift.chg>0.2?1:gift.chg<-0.2?-1:0;if(brent)bias+=brent.chg>1.5?-1:brent.chg<-1.5?1:0;}
      var big=!LV&&((all!=null&&Math.abs(all)>1.5)||(gift&&Math.abs(gift.chg)>0.7));var tn=LV?('Live read (Nifty '+pct(LV.lc)+(LV.vw==null?'':(LV.vw?', above':', below')+' VWAP')+'): '):'';
      if(PAGE==='stk')L.push('**Stocks plan:** '+tn+(bias>=1?'**bias is up.** Buy-side triggers have better odds; avoid chasing the first 15 minutes.':bias<=-1?'**bias is down.** Expect a weak open; gap-down stocks may bounce or slide, so wait for the 9:30 triggers and keep stops tight.':'**no clear bias.** Wait for stocks to trigger and trade only the strongest.')+(big?' Big overnight move, so expect high volatility at the open.':''));
      else L.push('**Options plan:** '+tn+(bias>=1?'**bias is up. Calls (buy)** and put writing favoured on dips.':bias<=-1?'**bias is down. Puts (buy)** and call writing favoured on bounces.':'**no clear bias.** Let the Renko/Signal tracker decide and avoid early entries.')+(big?' Big overnight move, so the first 15 minutes will be wild. Wait for the trend.':''));
    }else{
      var keys=PAGE==='mcx'?['GOLD','SILVER']:['GOLD','SILVER','CRUDEOIL'];
      (CM||[]).filter(function(x){return keys.indexOf(x.key)>-1&&!x.stale&&x.lp!=null}).forEach(function(x){var t=[];
        t.push('RIGHT NOW '+x.label+' ₹'+f(x.lp,0)+' ('+(x.chg_pct==null?'':pct(x.chg_pct))+', data till '+String(x.last_bar||'').slice(11)+')');
        if(x.vwap)t.push('**'+(x.lp>=x.vwap?'above':'below')+' its day average** (VWAP '+f(x.vwap,0)+')');
        if(x.orh!=null&&x.orl!=null)t.push('**'+(x.lp>x.orh?'broke above the opening range':x.lp<x.orl?'broke below the opening range':'still inside the opening range')+'**');
        t.push('**signal '+(x.signal||'WAIT')+(x.strength?' ('+x.strength+')':'')+'**');
        if(x.buyers&&x.buyers.score!=null)t.push('**buyers vs sellers '+x.buyers.score+'/100, '+x.buyers.label.toLowerCase()+'**');
        L.push(t.join(', ')+'.');
        if(x.vwap)readLines({name:x.label,px:x.lp,vwap:x.vwap,orh:x.orh,orl:x.orl,sc:x.buyers&&x.buyers.score},(CMH||{})[x.key],PAGE==='mcx'?'Calls side':'Buy side',PAGE==='mcx'?'Puts side':'Sell side').forEach(function(z){L.push(z)})});
      if(all!=null)L.push('Global equity cues are '+tone(all)+' ('+pct(all)+' average), a general risk-'+(all>0.3?'on':all<-0.3?'off':'neutral')+' backdrop.');
      if(gold)L.push('Gold '+f(gold.price)+' ('+pct(gold.chg)+'): '+(gold.chg>0.5?'rising, safe-haven or weak-dollar buying. Gold/Gold mini likely open higher.':gold.chg<-0.5?'falling, likely opens lower.':'quiet.'));
      if(sil)L.push('Silver '+f(sil.price)+' ('+pct(sil.chg)+'): '+(Math.abs(sil.chg)>1?'big move, silver is more volatile than gold, so expect wide swings.':'moderate.'));
      if(brent||wti){var o=brent||wti;L.push('Crude ('+o.label+') '+f(o.price)+' ('+pct(o.chg)+'): '+(o.chg>1.5?'rising, MCX crude likely opens higher.':o.chg<-1.5?'falling, MCX crude likely opens lower.':'no big move.'))}
      if(ng&&Math.abs(ng.chg)>2)L.push('Natural gas '+pct(ng.chg)+': very volatile, trade small.');
      if(cu)L.push('Copper '+f(cu.price)+' ('+pct(cu.chg)+'): '+(cu.chg>1?'strong, growth optimism.':cu.chg<-1?'weak, growth worries.':'steady.'));
      if(usd)L.push('USD/INR '+f(usd.price)+' ('+pct(usd.chg)+'): '+(usd.chg>0.2?'weaker rupee adds to MCX prices (all commodities priced in rupees).':usd.chg<-0.2?'stronger rupee trims MCX prices.':'little effect.'));
      if(usd&&usd.chg!=null){var ex=[[gold,'gold'],[sil,'silver'],[brent||wti,'crude'],[ng,'natural gas'],[cu,'copper']].filter(function(a){return a[0]&&a[0].chg!=null}).map(function(a){return 'MCX '+a[1]+' about '+pct(a[0].chg+usd.chg)});
        if(ex.length)L.push('Expected MCX move from overseas prices and the rupee (overseas % + USD/INR %): '+ex.join(', ')+'. MCX prices are in rupees, so a weaker rupee adds to them.')}
      if(tny)L.push('US 10-year yield '+(tny.bp>=0?'+':'')+tny.bp.toFixed(1)+' bp: '+(tny.bp>=5?'rising yields weigh on gold and silver.':tny.bp<=-5?'falling yields support gold and silver.':'steady.'));
      if(EV.some(function(e){return /Fed/.test(e)}))L.push('Fed rate decision is close: gold and silver often swing sharply around it.');
      if(dxy)L.push('Dollar index '+pct(dxy.chg)+': '+(dxy.chg>0.4?'stronger dollar is a headwind for gold/silver/crude.':dxy.chg<-0.4?'weaker dollar supports gold/silver/crude.':'neutral.'));
      var lg=(CM||[]).filter(function(x){return x.key==='GOLD'&&!x.stale})[0];if(lg&&lg.buyers&&lg.buyers.score!=null&&lg.vwap){var up=lg.lp>=lg.vwap&&lg.buyers.score>=55,dn=lg.lp<lg.vwap&&lg.buyers.score<=45;
        L.push('**Live read (gold):** **'+(up?'price above VWAP and buyers stronger, so '+(PAGE==='mcx'?'Calls are':'buying is')+' favoured on dips.':dn?'price below VWAP and sellers stronger, so '+(PAGE==='mcx'?'Puts are':'selling is')+' favoured on bounces.':'price and buyers do not agree yet, so wait for a clear side.')+'**')}
      L.push(PAGE==='mcx'?'MCX options plan: option premiums follow the futures, so buy only when the trend is clear after the open; time exit is 11:15 pm.':'Commodities plan: let the trend trackers confirm direction before entering; overnight moves can reverse after the US open.');
    }
    return L}
  /* plain reading of one market: who is in control, what would change it, how buyer strength moved today.
     x = {name, px, vwap, orh, orl, sc (buyer strength)}, H = today's strength history, up/dn = words for the two sides */
  function readLines(x,H,up,dn){var L=[],F=function(v){return f(v,0)},near=x.vwap&&Math.abs(x.px/x.vwap-1)<0.0002,
      vw=!x.vwap?0:near?0:x.px>x.vwap?1:-1,orr=x.orh==null||x.orl==null?0:x.px>x.orh?1:x.px<x.orl?-1:0,sc=x.sc,
      bs=sc==null?0:sc>=55?1:sc<=45?-1:0,bu=[vw,orr,bs].filter(function(v){return v>0}).length,be=[vw,orr,bs].filter(function(v){return v<0}).length;
    var parts=[(near?'price is sitting on VWAP ('+F(x.vwap)+')':vw>0?'price is above VWAP ('+F(x.vwap)+')':vw<0?'price is below VWAP ('+F(x.vwap)+')':''),
      (orr>0?'above the opening range':orr<0?'below the opening range':x.orh!=null?'inside the opening range':''),(sc!=null?'buyer strength '+sc+(bs>0?' (buyers stronger)':bs<0?' (sellers stronger)':' (balanced)'):'')].filter(Boolean);
    var verdict=bu>=2&&!be?'buyers are in control':be>=2&&!bu?'sellers are in control':bu&&be?'the signs disagree, neither side is in control':'neither side is in control';
    var pj=parts.join(', ');L.push('**'+x.name+': '+verdict+'.** '+pj.charAt(0).toUpperCase()+pj.slice(1)+'.');
    if(x.vwap&&x.orh!=null&&x.orl!=null)L.push('What would change it ('+x.name+'): **'+up+'** if price '+(vw>0?'holds above':'climbs back above')+' VWAP '+F(x.vwap)+(orr>0?'':' and breaks the range high '+F(x.orh))+' with buyer strength above 55. **'+dn+'** if price '+(vw<0?'stays below':'falls below')+' VWAP '+F(x.vwap)+(orr<0?'':' and the range low '+F(x.orl))+' with buyer strength below 45.'+(orr<0?' It has already broken its range low, so watch it first for the '+dn.replace(' side','')+' side.':orr>0?' It has already broken its range high, so watch it first for the '+up.replace(' side','')+' side.':''));
    var P=(H&&H.pts)||[];if(sc!=null&&P.length>=3){var hi=P.reduce(function(a,p){return p[1]>a[1]?p:a}),lo=P.reduce(function(a,p){return p[1]<a[1]?p:a});
      if(hi[1]-sc>=20)L.push('Buyer strength fell from '+hi[1]+' ('+hi[0]+') to '+sc+': **the earlier buying push has faded.**');
      else if(sc-lo[1]>=20)L.push('Buyer strength rose from '+lo[1]+' ('+lo[0]+') to '+sc+': **buyers are stepping in.**');
      else L.push('Buyer strength has stayed between '+lo[1]+' and '+hi[1]+' today: **no big shift.**')}
    return L}
  /* short Analysis: the signal line first, then only the key points; everything else under "All details" */
  function sigLine(){var o=[];
    if(FOR==='opt')(NIA||[]).forEach(function(r){if(r.error||!r.key)return;var d=r.direction,t=d==='CE'?'CALL':d==='PE'?'PUT':'WAIT',side=d==='CE'||d==='PE';
      o.push((r.key==='NIFTY'?'Nifty':'Sensex')+' **'+t+(side&&r.strength?' '+r.strength:'')+'** ('+(side?(d==='CE'?r.bull:r.bear)+'/5':r.bull+'↑ '+r.bear+'↓')+(r.sideways?', sideways':'')+')'+(r.stale?' [closed]':''))});
    else (CM||[]).filter(function(x){return (PAGE==='mcx'?['GOLD','GOLDM','SILVER','SILVERM']:['GOLD','SILVER','CRUDEOIL','NATURALGAS']).indexOf(x.key)>-1}).forEach(function(x){var g=x.signal||'WAIT',side=g!=='WAIT';
      o.push(x.label+' **'+g+(side&&x.strength?' '+x.strength:'')+'** ('+(side?(g==='BUY'?x.bull:x.bear)+'/5':(x.bull||0)+'↑ '+(x.bear||0)+'↓')+(x.sideways?', sideways':'')+')'+(x.stale?' [closed]':''))});
    return o.length?'**Signal now:** '+o.join(' · ')+'.':''}
  function isKey(x){var t=String(x).replace(/\*\*/g,'');
    return /^(Nifty|Gold|Silver|Crude|Gold mini|Silver mini|Crude oil)[^:]{0,20}: (buyers are|sellers are|neither|the signs)/.test(t)||/^What would change it/.test(t)||/^Buyers vs sellers:/.test(t)||/^Fall risk:/.test(t)||/^Option depth:/.test(t)||
      /opening is likely/.test(t)||/suggests a typical Nifty move/.test(t)||/plan:/.test(t)||/^Live read/.test(t)||/^Events:/.test(t)||/^Expected MCX move/.test(t)}
  function keyLines(all){var s0=sigLine(),k=all.filter(isKey),live=NI&&!NI.stale&&FOR==='opt';
    if(live)k=k.filter(function(x){return !/opening is likely/.test(String(x).replace(/\*\*/g,''))});      // after the open the gap guess is old news
    return (s0?[s0]:[]).concat(k)}
  window.__mvd=window.__mvd||false;
  function anHtml(it,j){var all=analyse(it,j),k=keyLines(all),rest=all.filter(function(x){return !isKey(x)}),li=function(x){return '<div style="margin-top:4px">• '+x.replace(/\*\*(.+?)\*\*/g,'<b>$1</b>')+'</div>'};
    return '<div style="margin-top:8px;padding:8px 10px;border:1px solid var(--bd);border-radius:10px;font-size:13px"><div style="display:flex;justify-content:space-between;align-items:center;gap:8px"><b>Analysis · key points</b><button type="button" id="mvanimg" class="mvan-share">📷 Share image</button></div>'+k.map(li).join('')+
      (rest.length?'<details style="margin-top:6px"'+(window.__mvd?' open':'')+' ontoggle="window.__mvd=this.open"><summary style="cursor:pointer;color:var(--pri)">All details ('+rest.length+' more)</summary>'+rest.map(li).join('')+'</details>':'')+
      '<div class="mut" style="margin-top:6px;font-size:11px">Rule-based summary of the figures above. Not advice.</div></div>'}
  // rich text for the share images: **bold** parts are drawn in bold; returns lines of [word, bold] pairs
  function rwrap(ctx,t,w,font,bfont){var words=[],b=false,ps=true;String(t).split(/(\*\*)/).forEach(function(p){if(p==='**'){b=!b;return}if(p==='')return;p.split(' ').forEach(function(x,i){if(x==='')return;words.push([x,b,i===0&&words.length>0&&!ps])});ps=/ $/.test(p)});   // [text, bold, glued to the word before (no space)]
    var lines=[],cur=[],cw=0,sp=function(){ctx.font=font;return ctx.measureText(' ').width}();
    words.forEach(function(wd){ctx.font=wd[1]?bfont:font;var ww=ctx.measureText(wd[0]).width,gap=cur.length&&!wd[2]?sp:0;if(cur.length&&!wd[2]&&cw+gap+ww>w){lines.push(cur);cur=[];cw=0;gap=0;wd=[wd[0],wd[1],false]}else if(!cur.length)wd=[wd[0],wd[1],false];cw+=gap+ww;cur.push(wd)});if(cur.length)lines.push(cur);return lines}
  function rdraw(ctx,line,x,y,font,bfont){var sp=(ctx.font=font,ctx.measureText(' ').width);line.forEach(function(wd,i){if(i&&!wd[2])x+=sp;ctx.font=wd[1]?bfont:font;ctx.fillText(wd[0],x,y);x+=ctx.measureText(wd[0]).width})}
  function plain(t){return String(t).replace(/\*\*/g,'')}
  function wrap(ctx,t,w){var o=[],ln='';t.split(' ').forEach(function(wd){var x=ln?ln+' '+wd:wd;if(ctx.measureText(x).width>w&&ln){o.push(ln);ln=wd}else ln=x});if(ln)o.push(ln);return o}
  function shareImg(j,it,groups,order,mood){var W=900,P=24,cols=3,cw=(W-2*P-(cols-1)*10)/cols,ch=64,cv=document.createElement('canvas'),c=cv.getContext('2d');
    var an=keyLines(analyse(it,j)),F1='20px sans-serif',F2='bold 20px sans-serif';var lines=[];an.forEach(function(x){rwrap(c,'• '+x,W-2*P,F1,F2).forEach(function(l){lines.push(l)})});
    var H=P+60+(mood?34:0);order.forEach(function(g){H+=30+Math.ceil(groups[g].length/cols)*(ch+8)});H+=40+lines.length*28+50;
    cv.width=W;cv.height=H;c.fillStyle='#fff';c.fillRect(0,0,W,H);c.fillStyle='#111';c.font='bold 30px sans-serif';c.fillText('SMP Morning view',P,P+30);
    c.font='18px sans-serif';c.fillStyle='#666';c.fillText('Updated '+(j.now_ist||''),P,P+56);var y=P+60;
    if(mood){c.fillStyle='#111';c.font='bold 20px sans-serif';wrap(c,mood,W-2*P).forEach(function(l){y+=26;c.fillText(l,P,y)});y+=8}
    order.forEach(function(g){y+=26;c.fillStyle='#666';c.font='bold 18px sans-serif';c.fillText(g,P,y);y+=8;groups[g].forEach(function(x,i){var cx=P+(i%cols)*(cw+10),cy=y+Math.floor(i/cols)*(ch+8);c.strokeStyle='#ccc';c.lineWidth=1;c.strokeRect(cx,cy,cw,ch);c.fillStyle='#666';c.font='16px sans-serif';c.fillText(x.label,cx+8,cy+22);c.fillStyle='#111';c.font='bold 20px sans-serif';c.fillText(f(x.price),cx+8,cy+50);if(x.chg!=null){c.fillStyle=x.chg>=0?'#0a7d32':'#c62828';c.font='bold 18px sans-serif';c.textAlign='right';c.fillText(pct(x.chg),cx+cw-8,cy+50);var pp=ptsOf(x);if(pp){c.font='15px sans-serif';c.fillText('('+pp+')',cx+cw-8,cy+22)}c.textAlign='left'}});y+=Math.ceil(groups[g].length/cols)*(ch+8)});
    y+=30;c.fillStyle='#111';c.font='bold 22px sans-serif';c.fillText('Analysis',P,y);lines.forEach(function(l){y+=28;rdraw(c,l,P,y,F1,F2)});
    y+=34;c.fillStyle='#888';c.font='15px sans-serif';c.fillText('Rule-based summary of the figures. Not advice. smpscanners.in',P,y);
    cv.toBlob(function(b){if(!b)return;if(window.SMPdeliver){SMPdeliver(b,'morning-view.png','Morning view');return}var fl=new File([b],'morning-view.png',{type:'image/png'});if(navigator.canShare&&navigator.canShare({files:[fl]})){navigator.share({files:[fl],title:'Morning view'}).catch(function(){})}else{var a=document.createElement('a');a.href=URL.createObjectURL(b);a.download='morning-view.png';document.body.appendChild(a);a.click();a.remove()}})}
  function shareAn(){if(!LAST)return;var j=LAST.j,an=keyLines(analyse(LAST.it,LAST.j)),W=900,P=28,cv=document.createElement('canvas'),c=cv.getContext('2d');
    var title=PAGE==='mcx'?'SMP MCX options · Analysis':PAGE==='com'?'SMP Commodities · Analysis':PAGE==='stk'?'SMP Stocks · Analysis':'SMP Options · Analysis';
    var F1='21px sans-serif',F2='bold 21px sans-serif';var lines=[];an.forEach(function(x){var w=rwrap(c,'• '+x,W-2*P-20,F1,F2);w.forEach(function(l,i){lines.push({l:l,ind:i?18:0,rn:/^RIGHT NOW/.test(plain(x))})});lines.push(null)});
    var ml=LAST.mood?(c.font='bold 20px sans-serif',wrap(c,LAST.mood,W-2*P)):[];
    var H=P+70+ml.length*27+16+lines.reduce(function(t,l){return t+(l?28:10)},0)+56;cv.width=W;cv.height=H;
    c.fillStyle='#fff';c.fillRect(0,0,W,H);c.fillStyle='#1e4fd6';c.fillRect(0,0,W,6);
    c.fillStyle='#13203b';c.font='bold 28px sans-serif';c.fillText(title,P,P+30);
    c.fillStyle='#5e6b82';c.font='17px sans-serif';c.fillText('Made '+new Date().toLocaleString('en-IN',{timeZone:'Asia/Kolkata',day:'2-digit',month:'short',hour:'2-digit',minute:'2-digit'})+' · overnight cues from '+String(j.now_ist||'').slice(12,17),P,P+56);var y=P+64;
    if(ml.length){c.fillStyle='#13203b';c.font='bold 20px sans-serif';ml.forEach(function(l){y+=27;c.fillText(l,P,y)})}
    y+=16;lines.forEach(function(l){y+=l?28:10;if(!l)return;c.fillStyle=l.rn?'#1e4fd6':'#13203b';rdraw(c,l.l,P+l.ind,y,F1,F2)});
    y+=40;c.fillStyle='#8a94a6';c.font='15px sans-serif';c.fillText('Rule-based summary of market figures. Not advice. SMP SCANNERS',P,y);
    cv.toBlob(function(b){if(!b)return;if(window.SMPdeliver)SMPdeliver(b,'smp-analysis.png','Analysis');else{var a=document.createElement('a');a.href=URL.createObjectURL(b);a.download='smp-analysis.png';document.body.appendChild(a);a.click();a.remove()}},'image/png')}
  function load(){var el=document.getElementById('mv');if(!el)return;
    var pn=FOR==='opt'?fetch(OPT+'?t='+Date.now()).then(function(r){return r.json()}).then(function(o){var n=(o.indices||[]).filter(function(x){return x.key==='NIFTY'})[0];if(n)NI=n;NIA=o.indices||null;NIH=(o.buyers_hist||{}).NIFTY||null;NC=n.stale?n.spot:n.prev}).catch(function(){}):fetch(COMJ+'?t='+Date.now()).then(function(r){return r.json()}).then(function(o){CM=o.items||null;CMH=o.buyers_hist||null}).catch(function(){});
    pn.then(function(){return fetch(RAW+'?t='+Date.now())}).then(function(r){return r.json()}).then(function(j){draw(el,j)}).catch(function(){el.innerHTML='<b>Morning view</b><div class="mut">No data yet. Run the "Morning view" workflow once.</div>'})}
  document.addEventListener('DOMContentLoaded',function(){var app=document.getElementById('app')||document.getElementById('br');if(app&&!document.getElementById('mv')){var d=document.createElement('div');d.className='card';d.id='mv';app.parentNode.insertBefore(d,app)}load();setInterval(load,60000)});
})();
