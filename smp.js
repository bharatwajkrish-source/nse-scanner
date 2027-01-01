window.addEventListener('beforeinstallprompt',function(e){e.preventDefault();window.SMPinstEv=e});
/* SMP SCANNERS - app bar + bottom menu, shared by all pages */
/* Deliver a picture made by a "Share image" button.
   Phone: the share menu (WhatsApp etc.).  PC: copy the picture (paste in WhatsApp with Ctrl+V) and also save it to Downloads,
   because the Windows share window only lists WhatsApp when the Store app is installed. */
/* Shared candle chart with level lines (Nifty/Sensex, gold, silver, commodities):
   tall, fitted to the candles, time grid; a level far outside the candles is shown at the edge with an arrow. */
/* index of the candle a trade time belongs to: the last candle starting at or before it, searched from the newest candle back
   without crossing into the previous day (times like "10:18"; dates like "2026-12-10" also work) */
window.SMPmarkIdx=function(T,t){if(!t||!T||!T.length)return -1;t=String(t);for(var i=T.length-1;i>=0;i--){var a=String(T[i]);if(i<T.length-1&&a>String(T[i+1]))break;if(a<=t)return i}return -1};
/* entry / exit markers on a premium line chart (P = [[time, price], ...]); marks = [{t, y, k:'buy'|'sell'|'exit', l}] */
/* Trade symbols for every chart, with the words right beside each symbol:
   yellow ▲ buy / call (under the price), red ▼ sell / put (above the price), purple ◆ exit (on the price).
   items = [{x, y (the price point), k:'buy'|'sell'|'exit', l (words)}]. If the words would cover another label they move to
   the other side of the symbol, or just above / below it, but always stay next to their own symbol. */
window.SMPmarkSvg=function(items,fs,xmin,xmax,ymin,ymax){var boxes=[],sh='',lb='';
  var hit=function(b){return boxes.some(function(o){return b[0]<o[2]&&b[2]>o[0]&&b[1]<o[3]&&b[3]>o[1]})};
  // pass 1: every symbol first, so no label is placed over any symbol; symbols are drawn last, on top
  items.forEach(function(m){m.cy=m.k==='buy'?m.y+11:m.k==='sell'?m.y-11:m.y;boxes.push([m.x-8,m.cy-8,m.x+8,m.cy+8])});
  items.forEach(function(m){var x=m.x,y=m.y,cy,col=m.k==='buy'?'#d99a00':m.k==='sell'?'#d0312d':'#7c3aed';
    if(m.k==='buy'){cy=y+11;sh+='<path d="M'+x+' '+(y+3)+' l8 14 h-16 z" fill="'+col+'" stroke="#fff" stroke-width="1"/>'}
    else if(m.k==='sell'){cy=y-11;sh+='<path d="M'+x+' '+(y-3)+' l8 -14 h-16 z" fill="'+col+'" stroke="#fff" stroke-width="1"/>'}
    else{cy=y;sh+='<path d="M'+x+' '+(y-8)+' l7 8 l-7 8 l-7 -8 z" fill="'+col+'" stroke="#fff" stroke-width="1.2"/>'}
    var w=m.l.length*fs*0.64,h=fs,cand=[[1,0],[-1,0],[1,-1],[1,1],[-1,-1],[-1,1],[1,-2],[1,2]],pick=null;
    for(var j=0;j<cand.length&&!pick;j++){var sd=cand[j][0],dy=cand[j][1]*(h+3),bx=sd>0?x+11:x-11-w,by=cy-h/2+dy,b=[bx,by,bx+w,by+h];
      if(b[0]<xmin||b[2]>xmax||b[1]<ymin||b[3]>ymax)continue;if(!hit(b))pick={b:b,sd:sd}}
    if(!pick){var sd0=x+11+w<=xmax?1:-1,bx0=sd0>0?x+11:x-11-w;var by0=cy-h/2;if(bx0<xmin){sd0=1;bx0=Math.max(xmin,Math.min(x-w/2,xmax+120-w));by0=m.k==='buy'?cy+10:cy-h-12;if(by0<ymin)by0=cy+10}pick={b:[bx0,by0,bx0+w,by0+h],sd:sd0}}
    boxes.push(pick.b);
    lb+='<text x="'+(pick.sd>0?pick.b[0]:pick.b[2])+'" y="'+(pick.b[3]-2)+'" text-anchor="'+(pick.sd>0?'start':'end')+'" font-size="'+fs+'" font-weight="700" fill="'+col+'" stroke="#fff" stroke-width="3" paint-order="stroke">'+m.l+'</text>'});
  return lb+sh};
window.SMPlineMarks=function(P,X,Y,marks,xmax,ymax){var T=P.map(function(p){return p[0]}),it=[];
  (marks||[]).forEach(function(m){if(m.y==null||!isFinite(m.y))return;var i=SMPmarkIdx(T,m.t);if(i<0)return;it.push({x:X(i),y:Y(m.y),k:m.k,l:m.l})});
  return SMPmarkSvg(it,10,2,xmax,2,ymax)};
/* the whole trading session on the time axis: empty slots for the minutes still to come (or not saved), so the day chart
   always runs from the open to the close, e.g. 9:15 am to 3:30 pm. s0 / s1 = session start / end as 'HH:MM'. */
window.SMPpad=function(c,s0,s1){if(!c||!c.t||c.t.length<2||!/^\d\d:\d\d$/.test(c.t[0]))return c;
  var mm=function(t){return +t.slice(0,2)*60+ +t.slice(3,5)},a=mm(s0),b=mm(s1),N=c.t.length,step=Infinity;
  for(var i=1;i<N;i++){var d=mm(c.t[i])-mm(c.t[i-1]);if(d>0&&d<step)step=d}if(!isFinite(step))return c;
  var last=mm(c.t[N-1]);if(last+step>b)b=last+step;var first=mm(c.t[0]);if(first<a)a=first;
  var slots=Math.ceil((b-a)/step),out={t:[]},keys=Object.keys(c).filter(function(k){return k!=='t'&&Array.isArray(c[k])&&c[k].length===N});
  keys.forEach(function(k){out[k]=[]});
  for(var j=0;j<slots;j++){var m=a+j*step;out.t.push(('0'+Math.floor(m/60)).slice(-2)+':'+('0'+m%60).slice(-2));keys.forEach(function(k){out[k].push(null)})}
  for(i=0;i<N;i++){var k2=Math.floor((mm(c.t[i])-a)/step);if(k2>=0&&k2<slots)keys.forEach(function(k){out[k][k2]=c[k][i]})}
  Object.keys(c).forEach(function(k){if(!(k in out))out[k]=c[k]});return out};
/* "Buyers vs sellers" box (Options page for Nifty / Sensex, MCX options page for gold / silver).
   B = the scan's block {score, label, time, vol, breadth, oi, heavy, book}; H = today's history {pts:[[time, score]]}. */
window.SMPBY={};
/* share image of one Buyers vs sellers box */
window.SMPbuyersShare=function(k){var A=SMPBY[k];if(!A)return;var B=A.B,s=B.score,W=900,P=36,cv=document.createElement('canvas'),c=cv.getContext('2d'),col=s>=55?'#0a7a3d':s<=45?'#c0392b':'#b7791f';
  var tmp=document.createElement('div');tmp.innerHTML=A.html;var lines=[...tmp.querySelectorAll('.byl')].map(function(e){return e.textContent.replace(/^• /,'')}),read=(tmp.querySelector('.byr')||{}).textContent||'';
  c.font='20px sans-serif';var wrap=function(t,w){var o=[],cur='';t.split(' ').forEach(function(x){var tr=cur?cur+' '+x:x;if(c.measureText(tr).width>w&&cur){o.push(cur);cur=x}else cur=tr});if(cur)o.push(cur);return o};
  c.font='bold 21px sans-serif';var rl=wrap(read,W-2*P);c.font='19px sans-serif';var ll=[];lines.forEach(function(t){wrap('• '+t,W-2*P).forEach(function(z){ll.push(z)})});
  var H=P+60+46+rl.length*28+12+ll.length*27+(A.H&&A.H.pts&&A.H.pts.length>1?120:0)+50;cv.width=W;cv.height=H;c.fillStyle='#fff';c.fillRect(0,0,W,H);c.fillStyle='#1e4fd6';c.fillRect(0,0,W,6);
  c.fillStyle='#13203b';c.font='bold 28px sans-serif';c.fillText('Buyers vs sellers'+(A.name?' · '+A.name:''),P,P+24);c.fillStyle='#5e6b82';c.font='16px sans-serif';c.fillText('Updated '+(B.time||'')+' · SMP SCANNERS',P,P+50);
  var y=P+72,bw=W-2*P-260,g=c.createLinearGradient(P,0,P+bw,0);g.addColorStop(0,'#f3c1bc');g.addColorStop(.5,'#f5e6b8');g.addColorStop(1,'#bfe5cc');c.fillStyle=g;c.fillRect(P,y,bw,16);c.fillStyle=col;c.fillRect(P+bw*s/100-3,y-5,6,26);
  c.font='bold 24px sans-serif';c.fillText(s+' · '+B.label,P+bw+16,y+16);y+=46;
  c.fillStyle='#13203b';c.font='bold 21px sans-serif';rl.forEach(function(t){c.fillText(t,P,y);y+=28});y+=12;c.font='19px sans-serif';ll.forEach(function(t){c.fillText(t,P,y);y+=27});
  var pts=A.H&&A.H.pts||[];if(pts.length>1){var gh=90,gw=W-2*P,X=function(i){return P+i/(pts.length-1)*gw},Y=function(v){return y+gh-v/100*gh};c.strokeStyle='#bbb';c.setLineDash([4,4]);c.beginPath();c.moveTo(P,Y(50));c.lineTo(P+gw,Y(50));c.stroke();c.setLineDash([]);c.strokeStyle=col;c.lineWidth=3;c.beginPath();pts.forEach(function(p,i){i?c.lineTo(X(i),Y(p[1])):c.moveTo(X(i),Y(p[1]))});c.stroke();c.fillStyle='#888';c.font='14px sans-serif';c.fillText(pts[0][0],P,y+gh+18);c.textAlign='right';c.fillText(pts[pts.length-1][0],P+gw,y+gh+18);c.textAlign='left';y+=gh+30}
  c.fillStyle='#888';c.font='14px sans-serif';c.fillText('0 = sellers in full control, 100 = buyers in full control. Not advice.',P,H-18);
  cv.toBlob(function(b){if(b&&window.SMPdeliver)SMPdeliver(b,'smp-buyers.png','Buyers vs sellers')},'image/png')};
window.SMPbuyers=function(B,H,name){if(!B||B.score==null)return'';var s=B.score,col=s>=55?'#0a7a3d':s<=45?'#c0392b':'#b7791f',
  fm=function(v,d){return Number(v).toLocaleString('en-IN',{maximumFractionDigits:d==null?0:d})},L=[];
  if(B.vol)L.push('<b>Volume</b> (last 30 min): buying '+B.vol.pct+'% / selling '+fm(100-B.vol.pct,1)+'%'+(B.vol.day!=null?' · whole day '+B.vol.day+'% buying':''));
  if(B.breadth)L.push('<b>Breadth</b>: Nifty 50 stocks <span class="up">'+B.breadth.up+' up</span> / <span class="dn">'+B.breadth.down+' down</span>');
  if(B.heavy)L.push('<b>Heavyweights</b> (top 10): '+B.heavy.up+' up / '+B.heavy.down+' down, average '+(B.heavy.avg>=0?'+':'')+B.heavy.avg+'%');
  if(B.oi)L.push('<b>Option writers</b>: put-call ratio '+(B.oi.pcr==null?'-':B.oi.pcr)+' · today '+(B.oi.put_add>=B.oi.call_add?'more puts written (support below)':'more calls written (resistance above)')+' · biggest put OI '+fm(B.oi.support)+', biggest call OI '+fm(B.oi.resist));
  if(B.book)L.push('<b>Order book</b> (futures): buy orders '+B.book.pct+'% / sell '+fm(100-B.book.pct,1)+'% <span class="mut">(orders can be pulled, so this counts least)</span>');
  var pts=(H&&H.pts)||[],trend='',sp='';
  if(pts.length>=2){var a=pts[Math.max(0,pts.length-6)][1],d=s-a;trend=d>=8?(s>=55?' and getting stronger':s<=45?', but losing grip':', tilting towards buyers'):d<=-8?(s>=55?', but losing grip':s<=45?' and getting stronger':', tilting towards sellers'):'';
    var W=300,Hh=70,n=pts.length,X=function(i){return n<2?0:i/(n-1)*W},Y=function(v){return Hh-v/100*Hh};
    sp='<svg viewBox="0 0 '+W+' '+(Hh+12)+'" style="width:100%;max-width:420px;height:auto;display:block;margin-top:4px"><line x1="0" x2="'+W+'" y1="'+Y(50)+'" y2="'+Y(50)+'" stroke="#8884" stroke-dasharray="3 3"/><polyline fill="none" stroke="'+col+'" stroke-width="2" points="'+pts.map(function(p,i){return X(i).toFixed(1)+','+Y(p[1]).toFixed(1)}).join(' ')+'"/><text x="0" y="'+(Hh+11)+'" font-size="9" fill="#888">'+pts[0][0]+'</text><text x="'+W+'" y="'+(Hh+11)+'" font-size="9" fill="#888" text-anchor="end">'+pts[n-1][0]+'</text></svg>'}
  var read=s>=65?'Buyers are clearly stronger'+trend+': dips are likely to be bought, so rising candles are more likely while this holds.':s>=55?'Buyers have a small edge'+trend+': a gentle up-move is more likely, but it can turn quickly.':s>45?'Buyers and sellers are balanced'+trend+': expect sideways candles; wait for a clear side.':s>35?'Sellers have a small edge'+trend+': rallies may fade.':'Sellers are clearly stronger'+trend+': rises are likely to be sold, so falling candles are more likely while this holds.';
  var key='b'+String(name||'').replace(/\W/g,'');
  var out='<div class="buyers" style="margin:8px 0;padding:8px 10px;border:1px solid var(--bd);border-radius:10px;font-size:13px"><div style="display:flex;justify-content:space-between;align-items:center;gap:6px;flex-wrap:wrap"><b>Buyers vs sellers'+(name?' · '+name:'')+'</b><span style="display:flex;align-items:center;gap:8px"><span class="mut" style="font-size:11px">updated '+(B.time||'')+'</span><button type="button" class="smp-share" onclick="SMPbuyersShare(\''+key+'\')">📷 Share image</button></span></div>'+
    '<div style="display:flex;align-items:center;gap:8px;margin-top:6px"><div style="flex:1;height:12px;border-radius:6px;background:linear-gradient(90deg,#f3c1bc,#f5e6b8,#bfe5cc);position:relative"><div style="position:absolute;left:calc('+s+'% - 2px);top:-3px;width:4px;height:18px;border-radius:2px;background:'+col+'"></div></div><b style="color:'+col+';white-space:nowrap">'+s+' · '+B.label+'</b></div>'+
    '<div class="byr" style="margin-top:6px;font-weight:600">'+read+'</div>'+L.map(function(x){return '<div class="byl" style="margin-top:3px">• '+x+'</div>'}).join('')+sp+
    '<div class="mut" style="font-size:11px;margin-top:4px">0 = sellers in full control, 100 = buyers in full control, 50 = balanced. Shows who is pushing now, not a promise of the next candle.</div></div>';
  SMPBY[key]={B:B,H:H,name:name,html:out};return out};
/* colour class for a top box: sideways wins (brown), then BUY / CE green, SELL / PE red, otherwise WAIT orange */
window.SMPsig=function(sig,side){sig=String(sig||'WAIT').toUpperCase();return side?'sg-side':sig==='BUY'||sig==='CE'?'sg-buy':sig==='SELL'||sig==='PE'?'sg-sell':'sg-wait'};
/* words in a top box: the call, its strength and how many of the 5 checks agree; sideways on its own line */
window.SMPsigTxt=function(sig,side,str,bu,be){sig=String(sig||'WAIT').toUpperCase();var t=sig==='CE'?'CALL':sig==='PE'?'PUT':sig,up=t==='BUY'||t==='CALL',dn=t==='SELL'||t==='PUT';
  if((up||dn)&&str)t+=' '+str;
  if(bu!=null&&be!=null)t+=' <span style="font-weight:500">'+(up?bu+'/5':dn?be+'/5':bu+'↑ '+be+'↓')+'</span>';
  return t+(side?'<br>SIDEWAYS':'')};
/* Option Strength Signal (spec "Option Strength Signal - NSE & MCX Options", 15 Dec 2026): a 0-100 score and a label
   for the option PREMIUM's own trend, from the buyer's side. Display only: it never changes signals or paper trades.
   P = [[HH:MM, premium], ...] (scan prices, about one every 2-3 minutes), type = 'CE' | 'PE',
   und = underlying closes (index / MCX future, 3-minute), expiry = 'DD-MM-YYYY', mkt = 'NSE' | 'MCX', key = remembers the last label.
   No volume / OI history is saved for option premiums, so participation is left out and the other four parts are rescaled. */
window.SMPOS={};
window.SMPoptStrength=function(P,type,und,expiry,mkt,key,C5){
  var mm=function(t){return +String(t).slice(0,2)*60+ +String(t).slice(3,5)},ist=new Date(Date.now()+5.5*36e5),nowM=ist.getUTCHours()*60+ist.getUTCMinutes(),
      today=('0'+ist.getUTCDate()).slice(-2)+'-'+('0'+(ist.getUTCMonth()+1)).slice(-2)+'-'+ist.getUTCFullYear(),
      S=mkt==='MCX'?{o:540,c:1410,skip:[[540,555],[1020,1035]],low:0}:{o:555,c:930,skip:[[555,570]],low:20},
      ns=function(r){return {label:'No signal',score:null,reason:r,parts:null}};
  // preferred: 5-minute candles of the contract over several days (EMA 89 / 233 need them); otherwise today's scan prices
  var five=!!(C5&&C5.c&&C5.c.length>=30),V=null,OI=null;
  if(five){P=C5.t.map(function(t,i){return [String(t).slice(-5),C5.c[i]]});V=C5.v;OI=C5.oi}
  P=(P||[]).filter(function(p){return p&&p[1]!=null&&isFinite(p[1])});
  if(P.length<12)return ns('too little premium history yet');
  var live=ist.getUTCDay()>0&&ist.getUTCDay()<6&&nowM>=S.o&&nowM<=S.c,lastM=mm(P[P.length-1][0]);
  if(live&&S.skip.some(function(w){return nowM>=w[0]&&nowM<w[1]}))return ns('first 15 minutes of the session');
  if(live&&nowM-lastM>(five?15:10))return ns('no fresh premium for over 10 minutes');
  if(five&&live&&V&&V.length>=3&&V.slice(-3).every(function(x){return !x}))return ns('zero volume for 3 bars');
  var ema=function(a,n){var k=2/(n+1),o=[],e=a[0];a.forEach(function(v,i){e=i?v*k+e*(1-k):v;o.push(e)});return o},
      cl=P.map(function(p){return +p[1]}),n=cl.length,c=cl[n-1],E1=ema(cl,89),E2=ema(cl,233),e1=E1[n-1],e2=E2[n-1],e1b=E1[Math.max(0,n-4)];
  // 1. structure (30)
  var gap=Math.abs(e1-e2)/c,st=(c>e1?12:0)+(c>e2?8:0)+(e1>e2&&gap>=0.005?10:0);
  // 2. Renko momentum (25): box 1% of the premium, at least Rs 1
  var box=Math.max(1,c*0.01),br=[],last=cl[0];cl.forEach(function(v){while(v>=last+box){last+=box;br.push(1)}while(v<=last-box){last-=box;br.push(-1)}});
  var b5=br.slice(-5),mo=5*b5.filter(function(x){return x>0}).length,red2=br.length>=2&&br[br.length-1]<0&&br[br.length-2]<0;
  // 3. EMA 89 slope over 3 bars (15)
  var chg=(e1-e1b)/e1b,sl=chg>0.001?15:chg>=-0.001?7:0;
  // 4. underlying confirmation (15)
  var u=0,uc=(und||[]).filter(function(v){return v!=null&&isFinite(v)}),want=type==='CE';
  if(uc.length>=24){var ue=ema(uc,20),a=(uc[uc.length-1]>ue[ue.length-1])===want,b=(uc[uc.length-1]>uc[uc.length-4])===want;u=a&&b?15:a||b?7:0}
  // 5. participation (15): volume above its 20-bar average 5; open interest against the premium over 3 bars up to 10
  var pa=null;
  if(five&&V&&V.length>=21){var vn=V[V.length-1],va=V.slice(-21,-1).reduce(function(a,b){return a+b},0)/20;pa=vn>va?5:0;
    if(OI&&OI.length>=4&&OI[OI.length-1]!=null&&OI[OI.length-4]!=null){var pu=cl[n-1]>cl[n-4],ou=OI[OI.length-1]>OI[OI.length-4];pa+=pu&&ou?10:pu&&!ou?7:!pu&&!ou?3:0}}
  var score=pa==null?Math.round((st+mo+sl+u)*100/85):st+mo+sl+u+pa,why=[];
  // adjustments
  var exp=expiry&&String(expiry).slice(0,10)===today;
  if(exp&&(mkt==='MCX'?nowM>=S.c-180:nowM>=780)){score-=10;why.push('expiry-day decay')}
  if(S.low&&c<S.low){score-=10;why.push('premium under ₹'+S.low)}
  score=Math.max(0,Math.min(100,score));
  var B=['Weak','Weakening','Moderate','Strong'],band=function(x){return x>=70?3:x>=55?2:x>=40?1:0},lv=band(score),reason='';
  // overrides
  if(c<e1&&red2&&lv>1){lv=1;reason='price below EMA 89, last 2 bricks down'}
  if(c<e1&&c<e2&&chg<0){lv=0;reason='below both EMAs, EMA 89 falling'}
  if(exp&&live&&S.c-nowM<=60&&lv>2){lv=2;reason='last hour of expiry day'}
  // hysteresis: change the label only when the score is 3+ points past the band edge, or the new label holds on the next fresh price
  var pv=SMPOS[key],tm=P[n-1][0];
  if(key&&pv&&pv.lv!==lv&&!reason){var edge=lv>pv.lv?[40,55,70][lv-1]:[40,55,70][pv.lv-1],far=Math.abs(score-edge)>=3;
    if(!far&&!(pv.pend===lv&&pv.pt!==tm)){SMPOS[key]={lv:pv.lv,pend:lv,pt:tm};lv=pv.lv;reason='holding the earlier label until the change is confirmed'}}
  if(key&&(!SMPOS[key]||SMPOS[key].lv===lv))SMPOS[key]={lv:lv,pend:null,pt:tm};
  return {label:B[lv],score:score,reason:reason||why.join(', '),
    parts:{five:five,part:pa,structure:st,bricks:mo,slope:sl,underlying:u,ema89:e1,ema233:e2,dist:(c/e1-1)*100,squeeze:gap<0.005,nb:b5}}};
window.SMPoptStrengthHtml=function(R,type,sold,undName){if(!R)return'';var col={'Strong':'#0a7a3d','Moderate':'#4d9e3a','Weakening':'#d97706','Weak':'#c0392b','No signal':'#888'}[R.label]||'#888',pt=R.parts;
  var h='<div style="margin:6px 0;padding:6px 10px;border-left:4px solid '+col+';background:#f8fafc;border-radius:6px;font-size:12.5px"><b>Premium strength ('+(type==='CE'?'Call':'Put')+' buyer view):</b> <b style="color:'+col+'">'+(R.score!=null?R.score+' · ':'')+R.label+'</b>'+(R.reason?' <span class="mut">— '+R.reason+'</span>':'');
  if(pt)h+='<div class="mut" style="margin-top:2px">'+(pt.dist>=0?'+':'')+pt.dist.toFixed(1)+'% from EMA 89 · structure '+pt.structure+'/30'+(pt.squeeze?' (EMAs squeezed, crossover not counted)':'')+' · bricks '+pt.bricks+'/25 · EMA 89 slope '+pt.slope+'/15 · '+(undName||'underlying')+' '+pt.underlying+'/15'+(pt.part!=null?' · volume/OI '+pt.part+'/15':' · no volume/OI, so rescaled to 100')+(pt.five?' · 5-minute candles':' · today\'s scan prices only (EMAs less reliable)')+'</div>';
  if(sold)h+='<div class="mut">You sold this option: a Weak premium is good for you.</div>';
  return h+'<div class="mut" style="font-size:11px">Current trend of this option\'s price only. Not a buy or sell call.</div></div>'};
/* Option chart with a strike dropdown (Options page: Nifty / Sensex, 10 strikes at 100-point steps; MCX options page:
   Gold / Silver). Data: optlive.json on the "live" branch, refreshed by the Live charts job about every 2 minutes. */
window.SMPOPT={d:null,sel:{},args:{},saved:(function(){try{return JSON.parse(localStorage.getItem('smp-optsel')||'{}')||{}}catch(e){return {}}})()};
window.SMPINDICES=window.SMPINDICES||[['NIFTY','Nifty'],['SENSEX','Sensex']];
window.SMPixKeys=function(){return (window.SMPINDICES||[]).map(function(x){return x[0]})};
window.SMPixName=function(key){var f=(window.SMPINDICES||[]).filter(function(x){return x[0]===key})[0];return f?f[1]:(key==='NIFTY'?'Nifty':key==='SENSEX'?'Sensex':key)};
function optSave(){try{localStorage.setItem('smp-optsel',JSON.stringify(SMPOPT.saved))}catch(e){}}
/* GitHub's branch file link is cached for up to 5 minutes. Ask GitHub which version is newest (an unchanged answer is free),
   then read that exact version, which is never stale. Falls back to the branch link if GitHub says no. */
/* raw.githubusercontent caches the live-branch file ~5 min and IGNORES a ?t= query, so the branch URL
   goes stale in ~5-7 min cycles. A per-commit SHA URL is immutable and always fresh. We look the SHA up
   via the GitHub API but cache it in localStorage (shared across every tab) with a ~90s TTL, so all tabs
   together stay well under the 60-requests/hour unauthenticated limit; on any rate-limit we reuse the last
   known SHA (still a real, fresh commit) rather than the stale branch. Result: data is at most ~90s old. */
window.SMPliveURL=(function(){
  var B='https://raw.githubusercontent.com/bharatwajkrish-source/nse-scanner/',
      API='https://api.github.com/repos/bharatwajkrish-source/nse-scanner/git/ref/heads/live',
      KEY='smp-live-sha',TTL=90000,bk=0;
  function cached(){try{var j=JSON.parse(localStorage.getItem(KEY)||'null');if(j&&/^[0-9a-f]{40}$/.test(j.sha)&&typeof j.at==='number')return j}catch(e){}return null}
  function store(sha){try{localStorage.setItem(KEY,JSON.stringify({sha:sha,at:Date.now()}))}catch(e){}}
  function url(f,sha){return sha?B+sha+'/'+f:B+'live/'+f+'?'+Date.now()}
  return function(f){
    var c=cached();
    if(c&&Date.now()-c.at<TTL)return Promise.resolve(url(f,c.sha));   // recent SHA, shared across tabs
    if(Date.now()<bk)return Promise.resolve(url(f,c&&c.sha));          // in rate-limit backoff: reuse last SHA
    return fetch(API,{cache:'no-cache'}).then(function(r){if(!r.ok){bk=Date.now()+120000;return null}return r.json()})
      .then(function(j){var sha=j&&j.object&&j.object.sha;if(/^[0-9a-f]{40}$/.test(sha||'')){store(sha);return url(f,sha)}return url(f,c&&c.sha)})
      .catch(function(){bk=Date.now()+120000;return url(f,c&&c.sha)});
  };
})();
window.SMPoptFetch=function(){return SMPliveURL('optlive.json').then(function(u){return fetch(u,{cache:u.indexOf('/live/')>0?'no-store':'default'})}).then(function(r){return r.ok?r.json():null}).then(function(j){if(j&&(!SMPOPT.d||String(j.asof)>=String(SMPOPT.d.asof)))SMPOPT.d=j}).catch(function(){})};
function optAge(a){a=String(a||'');return '<span class="optclk" style="display:block;font-size:13px;color:var(--fg);margin:2px 0" data-asof="'+a+'">'+optClk(a)+'</span>'}
function optClk(a){var t=Date.parse(a),now=new Date(),ist=new Date(now.getTime()+(330+now.getTimezoneOffset())*60000),p2=function(n){return (n<10?'0':'')+n},
  nowS=p2(ist.getHours())+':'+p2(ist.getMinutes())+':'+p2(ist.getSeconds()),hm=a.slice(11,19);
  if(!isFinite(t))return '🕒 Now '+nowS;var sec=Math.max(0,Math.round((now.getTime()-t)/1000)),late=sec>=180&&sec<36000,
  lag=sec<60?sec+' s':sec<3600?Math.floor(sec/60)+' min '+(sec%60)+' s':'';
  return '🕒 Now <b>'+nowS+'</b> · price as of <b>'+hm+'</b>'+(lag?' · <span style="'+(late?'color:#b45309;font-weight:700':'color:#0a7a3d;font-weight:600')+'">'+lag+' behind</span>':'')}
setInterval(function(){if(document.hidden)return;document.querySelectorAll('.optclk').forEach(function(e){e.innerHTML=optClk(e.dataset.asof)})},1000);
function optDedup(c){if(!c||!c.t)return c;var seen={},o={t:[],o:[],h:[],l:[],c:[],v:[]};for(var i=0;i<c.t.length;i++){if(seen[c.t[i]])continue;seen[c.t[i]]=1;['t','o','h','l','c','v'].forEach(function(k){if(c[k])o[k].push(c[k][i])})}if(c.d)o.d=c.d;return o}
function optInner(key){var A=SMPOPT.args[key]||{},D=SMPOPT.d,m=D&&D.meta&&D.meta[key];
  if(!m||!m.strikes||!m.strikes.length)return '<div class="mut">Option chart appears once the Live charts job is running'+(A.mkt==='MCX'?' (MCX hours)':' (market hours)')+'.</div>';
  var vol=function(t,k){var x=D.c[key+'|'+t+'|'+k];return x&&x.v?x.v.reduce(function(a,b){return a+(+b||0)},0):0};
  var SV=SMPOPT.saved[key]||null,S=SMPOPT.sel[key]||SV||{},ty=S.t||A.def||'CE',
    SL=(function(){var _l=(m.strikes||[]).filter(function(k){return D.c[key+'|'+ty+'|'+k]});return _l.length?_l:(m.strikes||[])})(),
    busiest=function(){var b=null,bv=0;SL.forEach(function(k){var v=vol(ty,k);if(v>bv){bv=v;b=k}});return b},
    sk=S['k'+ty]||S.k,st=sk&&SL.indexOf(sk)>-1?sk:(A.mkt==='MCX'&&vol(ty,m.atm)<100&&busiest())||(SL.indexOf(m.atm)>-1?m.atm:SL[Math.floor(SL.length/2)]),c=optDedup(D.c[key+'|'+ty+'|'+st]);
  SMPOPT.sel[key]=Object.assign({},S,{k:st,t:ty});var svk=SV&&(SV['k'+ty]||SV.k),miss=svk&&SL.indexOf(svk)<0,isSv=SV&&svk===st&&(SV['k'+ty]||SV.t===ty);var abCap=function(L,span){var nm2=SMPixName(key)+' '+st+' '+ty;return '<tr><td colspan="'+(span||10)+'" style="padding:4px 2px 5px;color:#334155;font-weight:600;border-bottom:1px solid #e5e7eb;font-size:12px">'+nm2+' &nbsp;·&nbsp; Peak '+fm(L.A)+' &nbsp;·&nbsp; Base '+fm(L.B)+((SW&&SW.d)?' &nbsp;·&nbsp; previous day '+SW.d:'')+'</td></tr>'};
  var fm=function(v){return Number(v).toLocaleString('en-IN',{maximumFractionDigits:2})},
    opts=SL.map(function(k){var v=A.mkt==='MCX'?vol(ty,k):null;return '<option value="'+k+'"'+(k===st?' selected':'')+'>'+fm(k)+(k===m.atm?' (ATM)':'')+(v!=null?' · '+v.toLocaleString('en-IN')+' traded':'')+'</option>'}).join(''),
    btn=function(t){return '<button type="button" data-optt="'+t+'" data-optk="'+key+'" style="padding:3px 12px;border-radius:8px;border:1.5px solid '+(t==='CE'?'#0a7a3d':'#c0392b')+';background:'+(ty===t?(t==='CE'?'#e3f6ea':'#fde8e7'):'#fff')+';font-weight:'+(ty===t?'700':'500')+'">'+(t==='CE'?'Call (CE)':'Put (PE)')+'</button>'};
  var h='<div style="display:flex;flex-wrap:wrap;gap:8px;align-items:center"><b>'+(A.name||key)+' option chart</b><select data-optk="'+key+'" style="padding:3px 6px">'+opts+'</select>'+btn('CE')+btn('PE')+(SV?'<span style="font-size:12px;color:#0a7a3d;font-weight:600">📌 Saved: '+(SV.kCE||SV.kPE?['CE','PE'].filter(function(x){return SV['k'+x]}).map(function(x){return x+' '+Number(SV['k'+x]).toLocaleString('en-IN')}).join(' · '):Number(SV.k).toLocaleString('en-IN')+' '+SV.t)+'</span><button type="button" data-optclr="'+key+'" style="padding:3px 10px;border-radius:8px;border:1px solid var(--bd);background:#fff;font-size:12px">Clear</button>':'')+(miss?'<span style="font-size:11px;color:#b45309">(saved strike is outside today\'s 10 strikes, showing nearest to price)</span>':'')+'<span class="mut" style="font-size:11px" data-sharetxt>3-minute candles · '+optAge(D.asof)+(m.expiry?' · expiry '+m.expiry:'')+'</span></div>';
  var _today=new Date().toLocaleDateString('en-CA',{timeZone:'Asia/Kolkata'});
  if(m&&m.day&&m.day<_today){var _pb=function(tt){var cc=optDedup((D.c||{})[key+'|'+tt+'|'+st]);if(!cc||!cc.h)return null;var hh=cc.h.filter(function(v){return v!=null}),ll=(cc.l||[]).filter(function(v){return v!=null});return hh.length?{A:Math.max.apply(null,hh),B:Math.min.apply(null,ll)}:null};var _ce=_pb('CE'),_pe=_pb('PE');
    h+='<div style="margin-top:6px;padding:7px 11px;border-radius:9px;background:#eff6ff;border:1px solid #bfdbfe;font-size:12px;color:#1e40af">🔄 <b>New day</b> — this is yesterday\'s ('+m.day+') chart; it resets at the open (~'+(A.mkt==='MCX'?'9:00':'9:15')+'). Today\'s Peak/Base for '+fm(st)+', from yesterday\'s high/low:'+(_ce?' <b>Call</b> P '+fm(_ce.A)+' / B '+fm(_ce.B):'')+(_pe?' · <b>Put</b> P '+fm(_pe.A)+' / B '+fm(_pe.B):'')+'</div>'}
  if(!c||!c.t||c.t.length<2)return h+'<div class="mut" style="margin-top:6px">No trades in this option yet today.</div>';
  var tv=vol(ty,st),nm=0;for(var i=1;i<c.c.length;i++)if(c.c[i]!==c.c[i-1])nm++;
  if(A.mkt==='MCX'&&(tv<50||nm<10))h+='<div style="margin-top:6px;padding:6px 10px;border-radius:8px;background:#fff7e6;border:1px solid #f5c26b;font-size:12px;color:#8a4b00"><b>Thin trading:</b> only '+tv.toLocaleString('en-IN')+' contracts traded today and the price changed '+nm+' times, so this chart is mostly flat lines. Pick a strike with more "traded" in the list, or follow the futures chart above, which moves every minute.</div>';
  var lt=c.c[c.c.length-1],o0=c.o[0],ch=(lt/o0-1)*100;
  h+='<span data-sharettl hidden>'+(A.name||key)+' '+fm(st)+' '+ty+' option chart</span><div style="margin-top:4px;font-size:13px" data-sharetxt>LTP <b>'+fm(lt)+'</b> <span class="'+(ch>=0?'up':'dn')+'">'+(ch>=0?'+':'')+ch.toFixed(1)+'% since open</span> · high '+fm(Math.max.apply(null,c.h))+' · low '+fm(Math.min.apply(null,c.l))+'</div>';
  if(window.SMPoptStrength){var R=SMPoptStrength(c.t.map(function(t,i){return [t,c.c[i]]}),ty,A.und&&A.und(),A.expiry,A.mkt,'ob:'+key+ty+st,(A.oc5||{})[key+'|'+ty+'|'+st]);h+='<div data-sharetxt>'+SMPoptStrengthHtml(R,ty,false,A.undName)+'</div>'}
  var SW=(D.lv||{})[key+'|'+ty+'|'+st],swx=(D.sw||{})[key],swl=[],MAN=null;
  try{var _m=JSON.parse(localStorage.getItem('smp-ab')||'{}');MAN=_m[key+'|'+ty+'|'+st+'|'+((m&&m.expiry)||'')+'|'+((m&&m.day)||'')]||_m[key+'|'+ty+'|'+st+'|'+((m&&m.expiry)||'')]||null}catch(e){}
  if(!MAN)MAN=SMPKS_DEF[key+'|'+ty+'|'+st+'|'+((m&&m.expiry)||'')+'|'+(m&&m.day||'')]||null;
  if(SW&&SW.A&&SW.B&&!SW.T6){var t0=SW;SW=SMPlvl(SW.A,SW.B);SW.tA=t0.tA;SW.tB=t0.tB;SW.d=t0.d}
  var KS=(MAN&&MAN.A>MAN.B)?SMPlvl(MAN.A,MAN.B):null;
  var abBox='<details style="margin-top:4px;font-size:12px"><summary style="cursor:pointer;color:#6d28d9">✏️ '+(KS?'Your own Peak / Base (from AK) · change':'Set your own Peak / Base (from AK) for this strike')+'</summary><div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap;margin-top:4px">Peak <input data-aba type="number" step="0.05" value="'+(MAN?MAN.A:'')+'" style="width:80px;padding:3px"> Base <input data-abb type="number" step="0.05" value="'+(MAN?MAN.B:'')+'" style="width:80px;padding:3px"><button type="button" data-absave="'+key+'|'+ty+'|'+st+'|'+((m&&m.expiry)||'')+'" style="padding:3px 10px;border-radius:8px;border:1px solid #6d28d9;background:#f3e8ff">Save</button>'+(MAN?'<button type="button" data-abclr="'+key+'|'+ty+'|'+st+'|'+((m&&m.expiry)||'')+'" style="padding:3px 10px;border-radius:8px;border:1px solid var(--bd);background:#fff">Use automatic</button>':'')+'<span class="mut">Saved on this device for this strike and expiry.</span></div></details>';
  if(SW&&SW.SMP){var hiNow=Math.max.apply(null,c.h),Ts=['T1','T2','T3','T4','T5','T6'],nx=null,brk=null;
    for(var i=0;i<c.c.length;i++)if(c.c[i]>SW.SMP){brk=c.t[i];break}
    Ts.forEach(function(t){if(nx==null&&SW[t]>lt)nx=t});
    var zone=lt>=SW.SMP?'<b style="color:#067a46">above SMP → trending</b>'+(brk?' (broke '+fm(SW.SMP)+' at '+brk+')':'')+(nx?' · next '+nx+' '+fm(SW[nx]):' · beyond T5'):lt>=SW.DSMP?'<b style="color:#b45309">between DSMP and SMP → sideways, wait</b> for a candle to break above SMP '+fm(SW.SMP):'<b style="color:#b03a2e">below DSMP → weak, no '+(ty==='CE'?'Call':'Put')+' buy</b>'+(lt<SW.DT2?' · below DT2 '+fm(SW.DT2):lt<SW.DT1?' · below DT1 '+fm(SW.DT1)+', next DT2 '+fm(SW.DT2):' · next DT1 '+fm(SW.DT1));
    h+='<div style="margin-top:4px;font-size:13px" data-sharetxt>SMP levels: '+zone+'<br><span class="mut" style="font-size:11px">Peak '+fm(SW.A)+(SW.tA?' at '+SW.tA:'')+' · Base '+fm(SW.B)+(SW.tB?' at '+SW.tB:'')+(SW.d?' on '+SW.d:'')+' · DT2 '+fm(SW.DT2)+' · DT1 '+fm(SW.DT1)+' · DSMP '+fm(SW.DSMP)+' · SMP '+fm(SW.SMP)+' · '+Ts.map(function(t){return t+' '+fm(SW[t])}).join(' · ')+' · Long SL '+fm(SW.LSL)+' · Short SL '+fm(SW.SSL)+(KS?'<br><b>Your Peak / Base (from AK):</b> Peak '+fm(KS.A)+' · Base '+fm(KS.B)+' · DSMP '+fm(KS.DSMP)+' · Short SL '+fm(KS.SSL)+' · Long SL '+fm(KS.LSL)+' · SMP '+fm(KS.SMP)+' · T1 '+fm(KS.T1):'')+'</span></div>'+abBox;
    swl.push({y:SW.DT2,n:'DT2',col:'#be185d'},{y:SW.DT1,n:'DT1',col:'#be185d'},{y:SW.DSMP,n:'DSMP',col:'#b45309'},{y:SW.B,n:'Base',col:'#9ca3af'},{y:SW.SSL,n:'Short SL',col:'#6b7280',dot:1},{y:SW.LSL,n:'Long SL',col:'#ea580c',dot:1},{y:SW.A,n:'Peak',col:'#9ca3af'},{y:SW.SMP,n:'SMP',col:'#6d28d9'});
    ['T1','T2','T3'].forEach(function(t){swl.push({y:SW[t],n:t,col:'#0e7490'})})}
  if(!SW||!SW.SMP)h+=abBox;
  var lv=swl.concat([{y:lt,n:'LTP',col:'#888'},{y:Math.max.apply(null,c.h),n:'Day high',sfx:' at '+c.t[c.h.indexOf(Math.max.apply(null,c.h))],col:'#067a46'},{y:Math.min.apply(null,c.l),n:'Day low',sfx:' at '+c.t[c.l.indexOf(Math.min.apply(null,c.l))],col:'#b03a2e'},{y:o0,n:'Open',col:'#1a56db'}]);
  try{var td=new Date().toLocaleDateString('en-CA',{timeZone:'Asia/Kolkata'});if(m.day&&m.day<td)h='<div style="margin:2px 0 4px;padding:4px 8px;border-radius:8px;background:#fef3c7;color:#92400e;font-size:12px;font-weight:700">Market closed · showing the last trading day, '+m.day+'</div>'+h}catch(e){}
  try{var PK=(D.premkt||{})[key],td2=new Date().toLocaleDateString('en-CA',{timeZone:'Asia/Kolkata'}),hhmm=new Date().toLocaleTimeString('en-GB',{timeZone:'Asia/Kolkata',hour:'2-digit',minute:'2-digit'});
    if(PK&&PK['for']===td2&&hhmm<'09:15'){var L=PK.lv&&PK.lv[key+'|'+ty+'|'+st];
      if(L&&L.SMP){var row=function(n,v,c){return '<tr><td style="padding:1px 8px 1px 0;color:#555">'+n+'</td><td style="text-align:right;font-weight:700;color:'+(c||'#111')+'">'+fm(v)+'</td></tr>'};
        h='<div style="margin:2px 0 6px;padding:8px 10px;border-radius:10px;background:#eef2ff;border:1px solid #c7d2fe"><div style="font-weight:700;color:#3730a3;margin-bottom:3px">📐 Today\'s ranges · '+SMPixName(key)+' '+st+' '+ty+' <span class="mut" style="font-weight:400">(from '+(L.d||PK.from||'')+', before open)</span></div>'
          +'<table style="font-size:12px;border-collapse:collapse">'+row('Peak (A)',L.A,'#6d28d9')+row('Base (B)',L.B,'#6d28d9')+row('SMP (trend above)',L.SMP,'#067a46')+row('Short SL',L.SSL)+row('DSMP',L.DSMP,'#b45309')+row('Long SL',L.LSL)+row('T1 · T2 · T3',L.T1)+'</table>'
          +'<div class="mut" style="font-size:11px;margin-top:3px">T1 '+fm(L.T1)+' · T2 '+fm(L.T2)+' · T3 '+fm(L.T3)+' · DT1 '+fm(L.DT1)+' · DT2 '+fm(L.DT2)+'. Market opens 9:15; the chart fills in then.</div></div>'+h}
      else h='<div style="margin:2px 0 6px;padding:6px 10px;border-radius:10px;background:#eef2ff;color:#3730a3;font-size:12px">📐 Today\'s ranges are ready for the near-the-money strikes. Pick one of those to see Peak/Base before the open.</div>'+h}}catch(e){}
  var MK='smp';try{MK=localStorage.getItem('smp-mk')||'smp'}catch(e){}
  var rk=[],rtx=[],SD=window.SCAND,TR=SD&&((SD.track4||{})[key]||(SD.otrack4||{})[key]),day=(c.d||(D.asof||'').slice(0,10)),nIn=0;
  (TR||[]).forEach(function(t){if(t.side!==ty||(day&&t.date&&t.date!==day))return;(t.legs||[]).forEach(function(g){if(+g.strike!==+st)return;if(MK==='all'||MK==='renko')nIn++;
    if(MK!=='renko'&&MK!=='all'){nIn++;rtx.push(t.time+' in '+fm(g.entry)+((g.exit_at||g.stop_at)&&g.exit_price!=null?' → '+(g.exit_at||g.stop_at)+' out '+fm(g.exit_price)+' ('+(g.exit_price>=g.entry?'+':'')+fm(g.exit_price-g.entry)+' pts)':''));return}
    rk.push({t:t.time,k:'buy',l:'in '+t.time+' · '+fm(g.entry)});var stp=[[t.time,g.stop]],tbk=g.tb||0,risk=Math.abs(g.entry-g.stop),ie0=(function(){for(var q=0;q<c.t.length;q++)if(c.t[q]>=t.time)return q;return c.t.length})(),xt0=g.exit_at||g.stop_at,kmax=0;
    if(g.be_hit&&risk){for(var q=Math.max(0,ie0);q<c.t.length;q++){if(xt0&&c.t[q]>xt0)break;if(c.h[q]>=g.entry+risk*0.5){stp.push([c.t[q],g.entry]);break}}}
    [1,2,3,4,5].forEach(function(k){var at=g['t'+k+'_at'];if(at&&g['t'+k]!=null){stp.push([at,tbk?g['t'+k]-tbk:(k===1?g.entry:g['t'+(k-1)])]);kmax=k}});
    stp.sort(function(a,b){return a[0]<b[0]?-1:a[0]>b[0]?1:0});var last=stp[stp.length-1][1];
    rk.push({k:'path',pts:stp,end:xt0||c.t[c.t.length-1],l:'SL '+fm(last)});rtx.push(t.time+' in '+fm(g.entry)+((g.exit_at||g.stop_at)&&g.exit_price!=null?' → '+(g.exit_at||g.stop_at)+' out '+fm(g.exit_price)+' ('+(g.exit_price>=g.entry?'+':'')+fm(g.exit_price-g.entry)+' pts, '+(g.status||'')+')':' → still open, now '+fm(g.now)));var xt=g.exit_at||g.stop_at;if(xt&&g.exit_price!=null)rk.push({t:xt,k:'sell',l:'out '+xt+' · '+fm(g.exit_price)+' '+(g.exit_price>=g.entry?'+':'')+fm(g.exit_price-g.entry)})})});
  if(SW&&SW.SMP){var liveNow=!(m.day&&m.day<new Date().toLocaleDateString('en-CA',{timeZone:'Asia/Kolkata'})),ST=SMPlvTrades(c,SW,liveNow),lot=SMPLOT[key]||1,tot=0;
    ST.forEach(function(g){var tag=g.lvl==='SMP'?'SMP':g.lvl==='LSL'?'LSL':'SSL',pts=(g.open?g.now:g.exit)-g.entry-SMPfp(g.entry,lot);tot+=pts;if(MK!=='smp'&&MK!=='all')return;
      rk.push({t:g.t,k:'buy',l:tag+' in '+g.t+' · '+fm(g.entry)});if(!g.open)rk.push({t:g.xt,k:'sell',l:tag+' out '+g.xt+' · '+fm(g.exit)+' '+(pts>=0?'+':'')+fm(pts)});
      rk.push({k:'path',pts:g.path.slice(),end:g.open?c.t[c.t.length-1]:g.xt,l:'SL '+fm(g.stop)})});
    h+='<details class="smpst" style="margin:4px 0;font-size:12px"'+(ST.length?' open':'')+'><summary style="cursor:pointer;font-weight:700">SMP level trades on this strike (paper): '+(ST.length?ST.length+' · '+(tot>=0?'+':'')+fm(tot)+' pts · ₹'+Math.round(tot*lot).toLocaleString('en-IN')+' for 1 lot':'none')+'</summary>'
      +(ST.length?'<table data-share-title="'+SMPixName(key)+' '+st+' '+ty+' · SMP level trades · '+(m.day||'')+'" style="width:100%;border-collapse:collapse;margin-top:4px">'+abCap(SW,6)+'<tr style="text-align:left;color:#666"><th>Entry</th><th>Entry time · price</th><th>Exit time · price</th><th>Points</th><th>Value / lot</th><th>Premium used</th></tr>'+ST.map(function(g){var px=g.open?g.now:g.exit,pts=px-g.entry-SMPfp(g.entry,lot),col=pts>=0?'#067a46':'#b03a2e';return '<tr style="border-top:1px solid #eee"><td>'+g.type+'<div class="mut" style="font-size:11px">stop '+fm(g.stop0)+(g.hit.length?' · '+g.hit.join(', '):'')+'</div></td><td>'+g.t+' · '+fm(g.entry)+'</td><td>'+(g.open?'open · now '+fm(g.now):g.xt+' · '+fm(g.exit)+'<div class="mut" style="font-size:11px">'+g.why+'</div>')+'</td><td style="font-weight:700;color:'+col+'">'+(pts>=0?'+':'')+fm(pts)+'</td><td style="font-weight:700;color:'+col+'">'+(pts>=0?'+':'−')+'₹'+Math.round(Math.abs(pts)*lot).toLocaleString('en-IN')+'</td><td>₹'+Math.round(g.entry*lot).toLocaleString('en-IN')+'<div class="mut" style="font-size:11px">'+fm(g.entry)+' × '+lot+'</div></td></tr>'}).join('')+'<tr style="border-top:2px solid #ccc;font-weight:700"><td>Total</td><td></td><td></td><td style="color:'+(tot>=0?'#067a46':'#b03a2e')+'">'+(tot>=0?'+':'')+fm(tot)+'</td><td style="color:'+(tot>=0?'#067a46':'#b03a2e')+'">'+(tot>=0?'+':'−')+'₹'+Math.round(Math.abs(tot)*lot).toLocaleString('en-IN')+'</td><td class="mut" style="font-weight:400">1 lot = '+lot+'</td></tr></table>':'')
      +'<div class="mut" style="margin-top:3px">How it works: a 3-minute candle closing above <b>Short SL</b> (stop DSMP), <b>Long SL</b> (stop Short SL) or <b>SMP</b> (stop Long SL) is an entry. Targets are the next levels up; after the first target the stop moves to the entry, then to each earlier target. 9:15–2:45 entries, at most 3 a day, closed by 3:15.</div></details>'}
  var c5=optDedup((D.c5||{})[key+'|'+ty+'|'+st]),on5=!!(c5&&c5.t&&c5.t.length>1),liveN=!(m.day&&m.day<new Date().toLocaleDateString('en-CA',{timeZone:'Asia/Kolkata'})),lot2=SMPLOT[key]||1,nm=SMPixName(key)+' '+st+' '+ty;
  var smpsBlock=function(L,title,mk){if(!L||!L.SMP)return;var SS=SMPSTrades(on5?c5:c,L,liveN),tt=0,win=0;
    SS.forEach(function(g){var px=g.open?g.now:g.exit,p=px-g.entry-SMPfp(g.entry,lot2);tt+=p;if(p>0)win++;if(MK===mk||MK==='all'){var tg=mk==='smpsks'?'KS ':'';rk.push({t:g.t,k:'buy',l:tg+g.type+' '+g.t+' · '+fm(g.entry)});if(!g.open)rk.push({t:g.xt,k:'sell',l:tg+'out '+g.xt+' · '+fm(g.exit)+' '+(p>=0?'+':'')+fm(p)})}});
    SMPREP[mk]={n:SS.length,win:win,pts:tt};
    h+='<details style="margin:4px 0;font-size:12px"><summary style="cursor:pointer;font-weight:700">'+title+' ('+(on5?'5-minute':'3-minute')+' candles): '+(SS.length?SS.length+' · win '+win+'/'+SS.length+' · '+(tt>=0?'+':'')+fm(tt)+' pts · ₹'+Math.round(tt*lot2).toLocaleString('en-IN'):'none')+'</summary>'
      +(SS.length?'<table data-share-title="'+nm+' · '+title+' · '+(m.day||'')+'" style="width:100%;border-collapse:collapse;margin-top:4px;font-variant-numeric:tabular-nums">'+abCap(L,10)+'<tr style="text-align:right;color:#666"><th>#</th><th style="text-align:left">Type</th><th>Entry</th><th>In</th><th>Exit</th><th>Out</th><th>Diff</th><th>P&amp;L</th><th>Invest</th><th>Return</th></tr>'
        +SS.map(function(g,i){var px=g.open?g.now:g.exit,p=px-g.entry-SMPfp(g.entry,lot2),col=p>=0?'#067a46':'#b03a2e',inv=g.entry*lot2;return '<tr style="border-top:1px solid #eee;text-align:right;background:'+(p>=0?'#f0fdf4':'#fef2f2')+'"><td>'+(i+1)+'</td><td style="text-align:left">'+g.type+'<div class="mut" style="font-size:11px">stop '+fm(g.stop)+' · '+(g.open?'open':g.why)+'</div></td><td>'+fm(g.entry)+'</td><td>'+g.t+'</td><td>'+fm(px)+'</td><td>'+(g.open?'now':g.xt)+'</td><td style="color:'+col+';font-weight:700">'+(p>=0?'+':'')+fm(p)+'</td><td style="color:'+col+';font-weight:700">'+(p>=0?'+':'−')+'₹'+Math.round(Math.abs(p)*lot2).toLocaleString('en-IN')+'</td><td>₹'+Math.round(inv).toLocaleString('en-IN')+'</td><td style="color:'+col+'">'+(p>=0?'+':'')+(p/g.entry*100).toFixed(2)+'%</td></tr>'}).join('')
        +'<tr style="border-top:2px solid #ccc;font-weight:700;text-align:right"><td></td><td style="text-align:left">Total</td><td colspan="4" style="text-align:left;font-weight:400" class="mut">'+SS.length+' trades · win '+win+'/'+SS.length+' · A '+fm(L.A)+' · B '+fm(L.B)+' · 1 lot = '+lot2+'</td><td style="color:'+(tt>=0?'#067a46':'#b03a2e')+'">'+(tt>=0?'+':'')+fm(tt)+'</td><td style="color:'+(tt>=0?'#067a46':'#b03a2e')+'">'+(tt>=0?'+':'−')+'₹'+Math.round(Math.abs(tt)*lot2).toLocaleString('en-IN')+'</td><td colspan="2"></td></tr></table>':'')
      +'<div class="mut" style="margin-top:3px">How SMPS works: entry the moment the price trades 0.5 above a line it was below — <b>BUY</b> above SMP (stop A − 0.25), <b>BT1</b> above T1 (stop T1 − 3), <b>GRAY BUY</b> above Short SL (stop B + 1.5, target BL Up), <b>REV-BUY</b> back above DSMP (stop DSMP − 13, target B). BUY and BT1 exit when a candle closes below the previous candle\'s low. One trade at a time, re-entries allowed, entries 9:15–3:00, closed by 3:15. In the entry candle a stop counts only if the candle closes at or below it.</div></details>'};
  var SMPREP={};
  smpsBlock(SW,'SMPS trades (app Peak / Base)','smps');
  if(SW&&SW.SMP){var LD=SMPLadTrades(on5?c5:c,SW,liveN),lt=0,lw=0;
    LD.forEach(function(g){var px=g.open?g.now:g.exit,p=px-g.entry-SMPfp(g.entry,lot2);lt+=p;if(p>0)lw++;if(MK==='lad'||MK==='all'){rk.push({t:g.t,k:'buy',l:g.type+' '+g.t+' · '+fm(g.entry)});if(!g.open)rk.push({t:g.xt,k:'sell',l:'out '+g.xt+' · '+fm(g.exit)+' '+(p>=0?'+':'')+fm(p)})}});
    SMPREP.lad={n:LD.length,win:lw,pts:lt};
    h+='<details style="margin:4px 0;font-size:12px"><summary style="cursor:pointer;font-weight:700">Ladder trades — climb Base→Peak ('+(on5?'5-minute':'3-minute')+' candles): '+(LD.length?LD.length+' · win '+lw+'/'+LD.length+' · '+(lt>=0?'+':'')+fm(lt)+' pts':'no trades')+'</summary>'
      +'<div class="mut" style="margin-top:3px">AK-style laddering: buys as the premium climbs up through Short SL → Long SL → Peak → SMP → T1… (not only above the top like SMPS). Stop = the line just beneath; exits on a close below the last candle. Uses the app\'s Peak / Base.</div></details>';
    var TR=SMPTrendTrades(on5?c5:c,SW,liveN),tt2=0,tw=0;
    TR.forEach(function(g){var px=g.open?g.now:g.exit,p=px-g.entry-SMPfp(g.entry,lot2);tt2+=p;if(p>0)tw++;if(MK==='trend'||MK==='all'){rk.push({t:g.t,k:'buy',l:g.type+' '+g.t+' · '+fm(g.entry)});if(!g.open)rk.push({t:g.xt,k:'sell',l:'out '+g.xt+' · '+fm(g.exit)+' '+(p>=0?'+':'')+fm(p)})}});
    SMPREP.trend={n:TR.length,win:tw,pts:tt2};
    h+='<details style="margin:4px 0;font-size:12px"><summary style="cursor:pointer;font-weight:700">Trend-hold trades — stay in with trailing stop ('+(on5?'5-minute':'3-minute')+' candles): '+(TR.length?TR.length+' · win '+tw+'/'+TR.length+' · '+(tt2>=0?'+':'')+fm(tt2)+' pts':'no trades')+'</summary>'
      +'<div class="mut" style="margin-top:3px">Same entries as SMPS, but instead of jumping out on the next red candle it STAYS IN and trails the stop up the levels, exiting only when the price falls back about two levels. Rides one-way moves; fewer trades. Uses the app\'s Peak / Base.</div></details>'}
  if(SW&&SW.SMP){var sm=function(v){return '<b style="color:'+(v>=0?'#067a46':'#b03a2e')+'">'+(v>=0?'+':'')+fm(v)+'</b>'};
    h+='<div style="margin:4px 0;padding:5px 8px;border-radius:8px;background:#f5f3ff;font-size:12px" data-sharetxt>Strategies on this strike (points): SMP '+sm(tot||0)+' · SMPS '+sm((SMPREP.smps||{}).pts||0)+' · Ladder '+sm((SMPREP.lad||{}).pts||0)+' · Trend '+sm((SMPREP.trend||{}).pts||0)+'</div>'}
  if(nIn)h+='<div class="mut" style="font-size:12px" data-sharetxt>▲ / ▼ Renko 3-bricks (experimental) paper trade'+(nIn>1?'s':'')+' on this strike: '+rtx.join(' · ')+'</div>';
  h+='<div style="font-size:12px;margin:4px 0">Mark on chart: <select data-mk style="padding:3px 6px;border-radius:8px;border:1px solid var(--bd)">'+[['smp','SMP level trades'],['smps','SMPS trades (app Peak / Base)'],['lad','Ladder trades (climb Base→Peak)'],['trend','Trend-hold trades (trailing stop)'],['renko','Renko 3-bricks trades'],['all','All'],['none','None']].map(function(o){return '<option value="'+o[0]+'"'+(MK===o[0]?' selected':'')+'>'+o[1]+'</option>'}).join('')+'</select>'
    +' &nbsp; <label style="cursor:pointer"><input type="checkbox" data-fr'+(SMPFR.on?' checked':'')+'> Estimate live friction</label>'
    +(SMPFR.on?' <span class="mut" style="font-size:11px">(spread '+SMPFR.spreadPct+'% + slip '+SMPFR.slip+' + ₹'+SMPFR.costRs+'/trade) <button type="button" data-frset style="font-size:11px;padding:1px 6px;border-radius:6px;border:1px solid var(--bd);background:#fff">change</button></span>':'')
    +'</div>';
  return h+SMPchart(c,lv,rk,'opt:'+key+ty+st)}
window.SMPredrawAll=function(){document.querySelectorAll('[id^=optbox-]').forEach(function(b){var k=b.id.slice(7);try{b.innerHTML=optInner(k)}catch(er){}})};
document.addEventListener('click',function(e){var fb=e.target.closest&&e.target.closest('[data-frset]');if(fb){var sp=prompt('Spread % of premium per round trip',SMPFR.spreadPct);if(sp===null)return;var sl=prompt('Slippage points per trade',SMPFR.slip);if(sl===null)return;var co=prompt('Cost ₹ per round trip (brokerage+taxes)',SMPFR.costRs);if(co===null)return;SMPFR.spreadPct=+sp||0;SMPFR.slip=+sl||0;SMPFR.costRs=+co||0;try{localStorage.setItem('smp-frict',JSON.stringify(SMPFR))}catch(er){}SMPredrawAll();return}
  var b=e.target.closest&&e.target.closest('[data-absave],[data-abclr]');if(!b)return;var k=b.dataset.absave||b.dataset.abclr,M={};try{M=JSON.parse(localStorage.getItem('smp-ab')||'{}')}catch(x){}
  if(b.dataset.absave){var w=b.parentNode,A=+w.querySelector('[data-aba]').value,B=+w.querySelector('[data-abb]').value;if(!(A>B&&B>0)){alertless(w,'A must be higher than B');return}M[k]={A:A,B:B}}else delete M[k];
  try{localStorage.setItem('smp-ab',JSON.stringify(M))}catch(x){}var key=k.split('|')[0],bx=document.getElementById('optbox-'+key);if(bx)bx.innerHTML=optInner(key)});

/* SMP-level paper trades (option buyer), worked out from the option's own 3-minute candles and its DSMP / SMP levels.
   Entry: a candle CLOSES above a level after the previous close was at or below it (9:15 to 2:45, one open trade per strike,
   at most 3 entries a day). Three kinds of entry:
     Short SL entry: stop DSMP,     targets Long SL, SMP, T1, T2, T3
     Long SL entry:  stop Short SL, targets SMP, T1, T2, T3, T4
     SMP breakout:   stop Long SL,  targets T1, T2, T3, T4, T5
   Trailing: after the 1st target the stop moves to entry, after each next target to the target before it; the last target closes.
   If a candle touches both the stop and a target, the stop is counted (the safer reading). Still open at 3:15 pm: closed at that price. */
window.SMPLOT={NIFTY:65,SENSEX:20,GOLD:100,GOLDM:10,SILVER:30,SILVERM:5};
/* Estimated live friction per round-trip (so paper numbers sit closer to a real fill): spread (% of entry premium) + slippage (points) + cost (₹/round-trip, converted to points via lot). Off by default; user toggles on the option chart. */
window.SMPFR={on:false,spreadPct:0.4,slip:2,costRs:120};
try{var _fr=JSON.parse(localStorage.getItem('smp-frict')||'null');if(_fr)window.SMPFR=Object.assign(window.SMPFR,_fr)}catch(e){}
window.SMPfp=function(entry,lot){if(!SMPFR.on||!entry)return 0;return Math.round(((+entry)*(+SMPFR.spreadPct)/100+(+SMPFR.slip)+(+SMPFR.costRs)/(lot||1))*100)/100};
/* Stop breathing room: a stop only triggers once price is 0.5% beyond the stop level, and the exit is booked at that 0.5%-below price. Applied to every strategy's stop exit so a trade is not chopped by a razor-thin poke (e.g. a re-buy landing 0.5 pt above Short SL). */
window.SMPSB=0.005;window.SMPsb=function(s){return Math.round((+s)*(1-SMPSB)*100)/100};
/* Session clock per market: MCX runs 9:00am to 11:30pm with a 10:45pm entry cutoff; NSE engines keep their own literals. */
window.SMPses=function(key){return {mcx:(window.MV_FOR==='com'||/^(GOLD|SILVER)/.test(key)),o:'09:00',e:'22:45',c:'23:30',lbl:'11:30'}};
/* Freshest known premium for a strike: the latest-timestamped close across the 3-min and 5-min series
   (the engine runs on 5-min bars, but the 3-min series is usually a few minutes fresher for the live 'now'). */
window.SMPlastPx=function(D,keyFull){var pick=null;[(D&&D.c||{})[keyFull],(D&&D.c5||{})[keyFull]].forEach(function(raw){var cc=raw&&optDedup(raw);if(cc&&cc.t&&cc.t.length){var i=cc.t.length-1;if(cc.c[i]!=null&&(!pick||cc.t[i]>pick.t))pick={px:cc.c[i],t:cc.t[i]}}});return pick};

/* ---- Live market depth (via the Cloudflare Worker; see depth-worker/SETUP.md) ---- */
function SMPf2(n){return (n==null||isNaN(n))?'':Number(n).toLocaleString('en-IN',{minimumFractionDigits:2,maximumFractionDigits:2})}
function SMPqy(n){return (n==null)?'':Number(n).toLocaleString('en-IN')}
window.SMPdepthURL=function(v){try{if(v!==undefined)localStorage.setItem('smp-depth-url',(v||'').trim());return (localStorage.getItem('smp-depth-url')||'').trim().replace(/\/+$/,'')}catch(e){return ''}};
window.SMPdepthState={sym:null,label:'',last:null};
window.SMPdepthBox=function(){return '<div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-bottom:6px"><b>Live depth</b><input id="smpdepth-url" placeholder="paste your depth Worker URL" value="'+SMPdepthURL()+'" style="flex:1;min-width:200px;padding:4px 8px;border-radius:8px;border:1px solid var(--bd)"><span class="mut" style="font-size:11px">live \u00b7 updates ~3s</span><button type="button" class="smp-share" style="margin-left:auto" onclick="SMPdepthShare(this)">\ud83d\udcf7 Share image</button></div><div id="smpdepth-body"></div>'};
function SMPdepthLinesFor(S){var d=S&&S.last;if(!d||d.s!=='ok')return [];var bk=d.book||{},tb=+bk.totbuy||0,ts=+bk.totsell||0,tot=tb+ts,bp=tot?Math.round(tb/tot*100):50;
  var an=bp>=60?'buyers dominate the book \u2014 upward pressure':bp>=54?'buyers leaning ahead \u2014 mild upward pressure':bp>=47?'balanced \u2014 no clear pressure':bp>=41?'sellers leaning ahead \u2014 mild downward pressure':'sellers dominate the book \u2014 downward pressure';
  var L=[{t:(S.label||S.sym||'')+(bk.ltp!=null?'   \u00b7   LTP '+SMPf2(bk.ltp):'')+(bk.chp!=null?'   ('+(bk.chp>=0?'+':'')+bk.chp+'%)':''),b:true,c:(bk.chp>=0?'#0a7a3d':'#c0392b')},
    {t:'Buyers '+SMPqy(tb)+' ('+bp+'%)    vs    Sellers '+SMPqy(ts)+' ('+(100-bp)+'%)',b:false},
    {t:'Analysis: '+an,b:true}];
  var ltp=bk.ltp,hi=bk.h,lo=bk.l;
  if(ltp!=null&&hi!=null&&lo!=null&&hi>lo){var pp2=Math.round((ltp-lo)/(hi-lo)*100),vrd=pp2>=67?'near today\u2019s high \u2014 pricey, avoid chasing':pp2<=33?(bp>=54?'low end + buyers \u2014 good buy zone':bp<=46?'low end but sellers in control \u2014 wait':'low end \u2014 cheap, demand unclear'):(bp>=54?'mid-range + buying demand \u2014 can take a chance':bp<=46?'mid-range, sellers ahead \u2014 wait':'mid-range \u2014 no clear demand, wait');
    L.push({t:'Price check: '+pp2+'% of today\u2019s range ('+SMPf2(lo)+'\u2013'+SMPf2(hi)+') \u2014 '+vrd,b:true});}
  L.push({t:'As at '+new Date(d.ts||Date.now()).toLocaleString('en-IN',{day:'2-digit',month:'short',hour:'2-digit',minute:'2-digit',second:'2-digit',timeZone:'Asia/Kolkata'})+' IST \u00b7 paper info, not advice',b:false,c:'#64748b'});
  return L;}
window.SMPdepthShareLines=function(){return SMPdepthLinesFor(SMPdepthState)};
window.SMPdepth2ShareLines=function(){return SMPdepthLinesFor(window.SMPdepth2)};
window.SMPdepthShare=function(btn,bodyId){var tb=document.querySelector('#'+(bodyId||'smpdepth-body')+' table');if(!tb||!window.smpTableImage)return;var o=btn?btn.textContent:'';if(btn)btn.textContent='Making\u2026';
  try{var cv=window.smpTableImage(tb);cv.toBlob(function(b){if(btn)btn.textContent=o;if(b&&window.SMPdeliver)SMPdeliver(b,'live-depth.png','Live depth')},'image/png')}catch(e){if(btn)btn.textContent=o}};
window.SMPdepth2={sym:null,label:'',last:null};
window.SMPdepthBook=function(S,shareAttr){var url=SMPdepthURL();
  if(!url)return '<div class="mut" style="font-size:12px">Paste your depth Worker URL above to go live (one-time, see SETUP.md).</div>';
  if(!S.sym)return '<div class="mut" style="font-size:12px">Pick an instrument to see its live order book.</div>';
  var d=S.last;if(!d)return '<div class="mut" style="font-size:12px">Loading '+(S.label||S.sym)+' \u2026</div>';
  if(d.s!=='ok')return '<div class="mut" style="font-size:12px">'+((d.msg||'No depth')+' \u00b7 '+(S.label||S.sym))+'</div>';
  var bk=d.book||{},bids=bk.bids||[],ask=bk.ask||[],rows='';
  for(var i=0;i<5;i++){var b=bids[i]||{},a=ask[i]||{};rows+='<tr><td style="text-align:right;color:#0a7a3d">'+SMPqy(b.q)+'</td><td style="text-align:right;font-weight:600;color:#0a7a3d">'+SMPf2(b.p)+'</td><td style="width:12px"></td><td style="font-weight:600;color:#c0392b">'+SMPf2(a.p)+'</td><td style="color:#c0392b">'+SMPqy(a.q)+'</td></tr>'}
  var tb=+bk.totbuy||0,ts=+bk.totsell||0,tot=tb+ts,bp=tot?Math.round(tb/tot*100):50;
  var an=bp>=60?'buyers dominate the book \u2014 upward pressure on this price.':bp>=54?'buyers leaning ahead \u2014 mild upward pressure.':bp>=47?'book is balanced \u2014 no clear pressure either way.':bp>=41?'sellers leaning ahead \u2014 mild downward pressure.':'sellers dominate the book \u2014 downward pressure on this price.';
  var ltp=bk.ltp,hi=bk.h,lo=bk.l,prc='';
  if(ltp!=null&&hi!=null&&lo!=null&&hi>lo){var pp2=Math.round((ltp-lo)/(hi-lo)*100),vrd;
    if(pp2>=67)vrd='near today\u2019s <b style="color:#c0392b">high \u2014 pricey, avoid chasing</b>';
    else if(pp2<=33)vrd=(bp>=54?'at the <b style="color:#0a7a3d">low end + buyers stepping in \u2014 good buy zone</b>':bp<=46?'at the low end but sellers in control \u2014 wait for a turn':'at the <b style="color:#0a7a3d">low end</b> \u2014 cheap, demand unclear');
    else vrd=(bp>=54?'<b style="color:#0a7a3d">mid-range + buying demand \u2014 can take a chance</b>':bp<=46?'mid-range, sellers ahead \u2014 wait':'mid-range \u2014 no clear demand, wait');
    prc='<div style="font-size:11px;margin-top:4px"><b>Price check:</b> premium at '+pp2+'% of today\u2019s range ('+SMPf2(lo)+'\u2013'+SMPf2(hi)+'), '+vrd+'</div>';
  }
  return '<div style="font-weight:700;margin-bottom:3px">'+(S.label||S.sym)+(bk.ltp!=null?' \u00b7 LTP '+SMPf2(bk.ltp):'')+(bk.chp!=null?' <span style="color:'+(bk.chp>=0?'#0a7a3d':'#c0392b')+'">'+(bk.chp>=0?'+':'')+bk.chp+'%</span>':'')+'</div>'+
    '<table data-noshareimg="1" '+(shareAttr||'')+' style="width:100%;font-size:12px;border-collapse:collapse"><tr style="color:#888"><th style="text-align:right">Bid qty</th><th style="text-align:right">Bid</th><th></th><th style="text-align:left">Ask</th><th style="text-align:left">Ask qty</th></tr>'+rows+'</table>'+
    '<div style="margin-top:6px"><div style="display:flex;height:16px;border-radius:4px;overflow:hidden"><div style="width:'+bp+'%;background:#0a7a3d"></div><div style="width:'+(100-bp)+'%;background:#c0392b"></div></div><div class="mut" style="font-size:11px;display:flex;justify-content:space-between"><span>Buyers '+SMPqy(tb)+' ('+bp+'%)</span><span>Sellers '+SMPqy(ts)+' ('+(100-bp)+'%)</span></div></div>'+
    '<div style="font-size:11px;margin-top:5px"><b>Analysis:</b> '+an+'</div>'+prc+
    '<div class="mut" style="font-size:10px;margin-top:3px">Price check uses today\u2019s premium range; paper info, not advice. More green = buyers, more red = sellers. live \u00b7 '+new Date(d.ts||Date.now()).toLocaleTimeString('en-GB',{hour:'2-digit',minute:'2-digit',second:'2-digit',timeZone:'Asia/Kolkata'})+'</div>'};
window.SMPdepthRender=function(){var el=document.getElementById('smpdepth-body');
  if(el)el.innerHTML=SMPdepthBook(SMPdepthState,'data-share-title="'+((SMPdepthState.label||SMPdepthState.sym||'')+' \u00b7 live depth')+'" data-share-lines="SMPdepthShareLines"');
  var el2=document.getElementById('smpdepth-body2');if(el2)el2.innerHTML=SMPdepth2.sym?SMPdepthBook(SMPdepth2,'data-share-title="'+((SMPdepth2.label||SMPdepth2.sym||'')+' \u00b7 live depth')+'" data-share-lines="SMPdepth2ShareLines"'):''};
window.SMPdepthPoll=function(){var url=SMPdepthURL();if(!url)return;[SMPdepthState,SMPdepth2].forEach(function(S){if(S&&S.sym)fetch(url+'/depth?symbol='+encodeURIComponent(S.sym)+'&t='+Date.now(),{cache:'no-store'}).then(function(r){return r.json()}).then(function(j){S.last=j;SMPdepthRender()}).catch(function(){})})};
window.SMPdepthSet=function(sym,label){var S=SMPdepthState;if(sym!==S.sym){S.sym=sym||null;S.label=label||sym||'';S.last=null}SMPdepthRender();if(SMPdepthURL()&&S.sym)SMPdepthPoll()};
window.SMPdepth2Set=function(sym,label){var S=SMPdepth2;if(sym!==S.sym){S.sym=sym||null;S.label=label||sym||'';S.last=null}SMPdepthRender();if(SMPdepthURL()&&S.sym)SMPdepthPoll()};
document.addEventListener('input',function(e){if(e.target&&e.target.id==='smpdepth-url'){SMPdepthURL(e.target.value);SMPdepthState.last=null;SMPdepth2.last=null;SMPdepthRender();SMPdepthPoll()}});
if(!window.SMPdepthTimer){window.SMPdepthTimer=setInterval(function(){if(!document.hidden)SMPdepthPoll()},3000)}

/* Options live-depth card: Call/Put + strike picker, reads the scan's symbol map (SMPOPT.d.sym). */
window.SMPdepthOpt={k:null,t:null,s:null,cmp:false};try{window.SMPdepthOpt=Object.assign(window.SMPdepthOpt,JSON.parse(localStorage.getItem('smp-depth-opt')||'{}'))}catch(e){}
window.SMPdepthOptB={k:null,t:'PE',s:null};try{window.SMPdepthOptB=Object.assign(window.SMPdepthOptB,JSON.parse(localStorage.getItem('smp-depth-opt-b')||'{}'))}catch(e){}
window.SMPdepthOptKeys=[];
window.SMPdepthOptPick=function(f,v){var O=window.SMPdepthOpt;O[f]=v;if(f==='k')O.s=null;try{localStorage.setItem('smp-depth-opt',JSON.stringify(O))}catch(e){}SMPdepthOptSel()};
window.SMPdepthOptPickB=function(f,v){var O=window.SMPdepthOptB;O[f]=v;if(f==='k')O.s=null;try{localStorage.setItem('smp-depth-opt-b',JSON.stringify(O))}catch(e){}SMPdepthOptSel()};
window.SMPdepthCmp=function(on){window.SMPdepthOpt.cmp=!!on;try{localStorage.setItem('smp-depth-opt',JSON.stringify(window.SMPdepthOpt))}catch(e){}SMPdepthOptSel()};
function SMPdepthNm(k){return {NIFTY:'Nifty',SENSEX:'Sensex',GOLD:'Gold',GOLDM:'Gold mini',SILVER:'Silver',SILVERM:'Silver mini'}[k]||k}
var SMPdOff='padding:4px 9px;border-radius:7px;border:1px solid var(--bd);background:var(--bg);color:var(--fg);cursor:pointer;font-size:12px',SMPdOn='padding:4px 9px;border-radius:7px;border:1px solid #1a56db;background:#1a56db;color:#fff;cursor:pointer;font-size:12px';
function SMPdepthPicker(O,fn,keys,meta,D){var k=keys.indexOf(O.k)>=0?O.k:keys[0],m=meta[k]||{};
  var symo=D.sym||{},sset={};for(var kk in symo){var pp=kk.split('|');if(pp[0]===k&&(pp[1]==='CE'||pp[1]==='PE'))sset[+pp[2]]=1}
  var strikes=Object.keys(sset).map(Number);strikes=strikes.length?strikes.sort(function(a,b){return a-b}):(m.strikes||[]).slice().sort(function(a,b){return a-b});
  var t=O.t==='PE'?'PE':'CE',s=(O.s&&strikes.indexOf(+O.s)>=0)?+O.s:(strikes.indexOf(m.atm)>=0?m.atm:strikes[Math.floor(strikes.length/2)]);
  var seg=function(f,v,lbl,act){return '<button type="button" style="'+(act?SMPdOn:SMPdOff)+'" onclick="'+fn+'(\''+f+'\',\''+v+'\')">'+lbl+'</button>'};
  var idx=keys.length>1?keys.map(function(x){return seg('k',x,SMPdepthNm(x),x===k)}).join(' '):'<b>'+SMPdepthNm(k)+'</b>';
  var typ=seg('t','CE','Call',t==='CE')+' '+seg('t','PE','Put',t==='PE');
  var str='<select onchange="'+fn+'(\'s\',this.value)" style="'+SMPdOff+'">'+strikes.map(function(x){return '<option value="'+x+'" '+(x===s?'selected':'')+'>'+x+(x===m.atm?' \u00b7 ATM':'')+'</option>'}).join('')+'</select>';
  return {html:'<div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin:6px 0">'+idx+' <span style="flex-basis:8px"></span>'+typ+' '+str+'</div>',sym:(D.sym||{})[k+'|'+t+'|'+s]||null,label:SMPdepthNm(k)+' '+(t==='CE'?'Call':'Put')+' '+s,k:k};
}
function SMPdepthBreak(k){var IX=(window.SMPdepthIndex||{})[k]||{},brk='';
  if(IX.spot!=null&&IX.orh!=null&&IX.orl!=null){var pos=IX.spot>IX.orh?'above opening-range high '+Math.round(IX.orh)+' \u2014 <b style="color:#0a7a3d">breakout up</b>':IX.spot<IX.orl?'below opening-range low '+Math.round(IX.orl)+' \u2014 <b style="color:#c0392b">breakdown</b>':'inside opening range '+Math.round(IX.orl)+'\u2013'+Math.round(IX.orh)+' \u2014 no break yet';var vw=IX.vwap!=null?(IX.spot>=IX.vwap?', above VWAP':', below VWAP'):'';brk='<div style="font-size:12px;margin:2px 0 4px"><b>'+SMPdepthNm(k)+' '+Math.round(IX.spot)+'</b>: '+pos+vw+'</div>'}
  if(IX.spot!=null&&IX.ph!=null&&IX.pl!=null){var pc=IX.spot>IX.ph?'now above its high \u2014 <b style="color:#0a7a3d">buyers pushing</b>':IX.spot<IX.pl?'now below its low \u2014 <b style="color:#c0392b">sellers pushing</b>':'still inside \u2014 no push yet';brk+='<div class="mut" style="font-size:12px;margin:0 0 4px">Last 3-min candle '+Math.round(IX.pl)+'\u2013'+Math.round(IX.ph)+': '+pc+'</div>'}
  return brk}
/* Market-direction read for a top banner: is the underlying breaking out, breaking down, or failing (a poke past the
   opening range that snapped back inside). o = {name, spot, orh, orl, vwap, dayHigh, dayLow, up, dn}. up/dn = side labels
   (CALL/PUT for index & MCX options, BUY/SELL for commodities). */
window.SMPdirBanner=function(o){o=o||{};var f=function(v){return v==null||!isFinite(v)?'-':Math.round(v).toLocaleString('en-IN')};
  var spot=o.spot,orh=o.orh,orl=o.orl,vw=o.vwap,dh=o.dayHigh,dl=o.dayLow,up=o.up||'CALL',dn=o.dn||'PUT',nm=o.name||'';
  if(spot==null||!isFinite(spot))return '<tr style="border-top:1px solid var(--bd)"><td style="white-space:nowrap"><b>'+nm+'</b></td><td style="color:var(--mut)">no price yet</td></tr>';
  if(o.forming)return '<tr style="border-top:1px solid var(--bd)"><td style="white-space:nowrap;vertical-align:top;padding:4px 8px 4px 0"><b>'+nm+' '+f(spot)+'</b></td><td style="padding:4px 0"><span style="color:#6b7280;font-weight:600">Opening range still forming</span><br><span style="color:var(--mut);font-size:12px">break read becomes reliable after '+(o.orEnd||'the opening range')+'</span></td></tr>';
  var vwTxt=(vw!=null&&isFinite(vw))?(spot>=vw?'above VWAP':'below VWAP'):'';
  var buf=spot*0.0006;   // ~0.06% clearance so a 1-tick poke past the range is not called a break
  var widePct=(orh!=null&&orl!=null&&orh>orl)?(orh-orl)/spot*100:null;
  var wideThresh=o.wideThresh!=null?o.wideThresh:0.4;
  var isWide=widePct!=null&&widePct>wideThresh;
  var wideTag=isWide?' \u00b7 \u26a0 wide range '+widePct.toFixed(2)+'% (volatile open, less reliable)':'';
  var clearUp=orh!=null&&spot>orh+buf, clearDn=orl!=null&&spot<orl-buf;
  var failUp=orh!=null&&dh!=null&&dh>orh+buf&&spot<=orh, failDn=orl!=null&&dl!=null&&dl<orl-buf&&spot>=orl;
  var testUp=orh!=null&&spot>orh&&!clearUp, testDn=orl!=null&&spot<orl&&!clearDn;
  var icon,col,verdict,detail;
  if(clearUp){icon='\u25b2';col='#0a7a3d';verdict='Breaking up \u2014 favours '+up;detail='above opening-range high '+f(orh)+(vwTxt?', '+vwTxt:'')+wideTag;}
  else if(clearDn){icon='\u25bc';col='#c0392b';verdict='Breaking down \u2014 favours '+dn;detail='below opening-range low '+f(orl)+(vwTxt?', '+vwTxt:'')+wideTag;}
  else if(failUp){icon='\u26a0';col='#b45309';verdict='Failed break up \u2014 watch for reversal down';detail='poked '+f(dh)+' above the range then fell back inside'+(vwTxt?', now '+vwTxt:'')+wideTag;}
  else if(failDn){icon='\u26a0';col='#b45309';verdict='Failed break down \u2014 watch for reversal up';detail='dipped '+f(dl)+' below the range then came back inside'+(vwTxt?', now '+vwTxt:'')+wideTag;}
  else if(testUp){icon='\u25b3';col='#b45309';verdict='Testing the high \u2014 not a clean break yet';detail='just above '+f(orh)+' but inside the buffer'+(vwTxt?', '+vwTxt:'')+wideTag;}
  else if(testDn){icon='\u25bd';col='#b45309';verdict='Testing the low \u2014 not a clean break yet';detail='just below '+f(orl)+' but inside the buffer'+(vwTxt?', '+vwTxt:'')+wideTag;}
  else {icon='\u27a1';col='#6b7280';verdict='Inside opening range \u2014 no break yet';detail='range '+f(orl)+'\u2013'+f(orh)+(widePct!=null?' ('+widePct.toFixed(2)+'%)':'')+(vwTxt?', '+vwTxt:'')+wideTag;}
  return '<tr style="border-top:1px solid var(--bd)"><td style="white-space:nowrap;vertical-align:top;padding:4px 8px 4px 0"><b>'+icon+' '+nm+' '+f(spot)+'</b></td><td style="padding:4px 0"><span style="color:'+col+';font-weight:600">'+verdict+'</span><br><span style="color:var(--mut);font-size:12px">'+detail+'</span></td></tr>'};
/* Neutral gap-size context from the GIFT Nifty gap % (no direction claim): big gap = conviction move likely, small = choppy. */
window.SMPgapNote=function(g){if(g==null||!isFinite(g))return '';var a=Math.abs(g),sign=(g>=0?'+':'');
  var tone=a>=0.7?'big gap \u2014 opens often move with conviction one way (can still fade); let the 15-min range set first':a<=0.5?'small/flat gap \u2014 opens are often two-sided and choppy; extra caution in the first 15 min':'moderate gap \u2014 direction not clear from the gap alone';
  var col=a>=0.7?'#0a7a3d':a<=0.5?'#b45309':'#6b7280';
  return '<div style="font-size:12px;margin:2px 0 6px;padding:4px 8px;background:var(--bg);border:1px solid var(--bd);border-radius:8px;color:'+col+'"><b>GIFT Nifty gap '+sign+g.toFixed(2)+'%</b> <span style="color:var(--mut)">\u00b7 '+tone+'</span></div>'};
window.SMPdirStrip=function(list,note,gapNote){list=(list||[]).filter(Boolean);if(!list.length)return '';
  return '<div class="card" data-nodl style="border-left:4px solid var(--up);padding:10px 12px;margin-bottom:10px"><div style="font-weight:700;margin-bottom:4px">Market direction \u2014 break or fail</div>'+(gapNote||'')+'<table data-share-title="Market direction \u2014 break or fail" style="width:100%;border-collapse:collapse;font-size:13px"><tr style="color:var(--mut);text-align:left;font-size:11px"><th style="padding-right:8px">Underlying</th><th>Direction</th></tr>'+list.map(function(o){return SMPdirBanner(o)}).join('')+'</table><div style="color:var(--mut);font-size:11px;margin-top:5px;border-top:1px solid var(--bd);padding-top:4px">'+(note||'Above the opening range (first 15 minutes \u2014 options 9:15\u20139:30, MCX 9:00\u20139:15) = breakout that way; a poke past it that snaps back = failed break, which often reverses. VWAP confirms the side. Paper guide, not advice.')+'</div></div>'};
function SMPdepthOptSel(){var box=document.getElementById('smpdepth-optsel');if(!box)return;var D=(typeof SMPOPT!=='undefined'&&SMPOPT.d)||{},meta=D.meta||{},box2=document.getElementById('smpdepth-optsel2');
  var keys=(window.SMPdepthOptKeys||[]).filter(function(k){return meta[k]&&(meta[k].strikes||[]).length});
  if(!keys.length){box.innerHTML='<div class="mut" style="font-size:12px">Waiting for the scan to list strikes (during market hours).</div>';SMPdepthSet(null,'');if(box2)box2.innerHTML='';SMPdepth2Set(null,'');return}
  var A=SMPdepthPicker(window.SMPdepthOpt,'SMPdepthOptPick',keys,meta,D);
  box.innerHTML=SMPdepthBreak(A.k)+A.html;SMPdepthSet(A.sym,A.label);
  if(box2){
    if(!window.SMPdepthOpt.cmp){box2.innerHTML='<button type="button" style="'+SMPdOff+';margin-top:2px" onclick="SMPdepthCmp(1)">+ Compare another book</button>';SMPdepth2Set(null,'')}
    else{var B=SMPdepthPicker(window.SMPdepthOptB,'SMPdepthOptPickB',keys,meta,D);
      box2.innerHTML='<div style="border-top:1px dashed var(--bd);margin-top:10px;padding-top:6px;display:flex;justify-content:space-between;align-items:center"><b style="font-size:12px">Compare with</b><span style="display:flex;gap:6px"><button type="button" class="smp-share" onclick="SMPdepthShare(this,\'smpdepth-body2\')">\ud83d\udcf7 Share image</button><button type="button" style="'+SMPdOff+'" onclick="SMPdepthCmp(0)">\u2715 close</button></span></div>'+SMPdepthBreak(B.k)+B.html;SMPdepth2Set(B.sym,B.label)}
  }
}
window.SMPdepthOptCard=function(elId,keys){var el=document.getElementById(elId);if(!el||!window.SMPdepthBox)return;window.SMPdepthOptKeys=keys;
  if(!document.getElementById('smpdepth-body'))el.innerHTML='<h2 style="margin:0 0 6px">Live market depth</h2>'+SMPdepthBox().replace('<div id="smpdepth-body"></div>','<div id="smpdepth-optsel"></div><div id="smpdepth-body"></div><div id="smpdepth-optsel2"></div><div id="smpdepth-body2"></div>');
  SMPdepthOptSel()
};
window.SMPlvTrades=function(c,L,live,S){var T=[],cur=null,n=c.t.length,last=live?n-1:n;if(!L||!L.SMP||n<2)return T;
  var kinds=[['SMP','SMP breakout','LSL',['T1','T2','T3','T4','T5']],['LSL','Long SL entry','SSL',['SMP','T1','T2','T3','T4']],['SSL','Short SL entry','DSMP',['LSL','SMP','T1','T2','T3']]];
  for(var i=1;i<n;i++){var t=c.t[i],h=c.h[i],l=c.l[i],cl=c.c[i];if(h==null||l==null||cl==null)continue;
    if(cur){var g=cur;if(l<=SMPsb(g.stop)){g.exit=SMPsb(g.stop);g.xt=t;g.why=g.k===0?'Stop':'Trailing stop after '+g.tg[g.k-1];g.path.push([t,g.stop]);T.push(g);cur=null}
      else{while(g.k<g.tg.length&&h>=L[g.tg[g.k]]){g.hit.push(g.tg[g.k]+' '+t);g.k++;var ns=g.k===1?g.entry:L[g.tg[g.k-2]];if(ns>g.stop){g.stop=ns;g.path.push([t,ns])}}
        if(g.k>=g.tg.length){g.exit=L[g.tg[g.tg.length-1]];g.xt=t;g.why='Last target '+g.tg[g.tg.length-1];T.push(g);cur=null}
        else if(t>=(S&&S.mcx?'23:30':'14:45')){g.exit=cl;g.xt=t;g.why=(S&&S.mcx?'11:30':'2:45')+' pm close';T.push(g);cur=null}}
      continue}
    if(i>=last||t<(S&&S.mcx?'09:00':'09:15')||t>(S&&S.mcx?'22:45':'14:45')||T.length>=3)continue;var pc=c.c[i-1];if(pc==null)continue;
    for(var j=0;j<kinds.length;j++){var K=kinds[j],lv0=L[K[0]];if(pc<=lv0&&cl>lv0){cur={type:K[1],lvl:K[0],t:t,entry:cl,stop:L[K[2]],stop0:L[K[2]],tg:K[3],k:0,hit:[],path:[[t,L[K[2]]]]};break}}}
  if(cur){cur.open=1;cur.now=c.c[n-1];cur.nowt=c.t[n-1];T.push(cur)}return T};

/* SMPS paper trades (rules taken from the user's other charting tool, 19 Dec 2026), from the option's 3-minute candles and its levels.
   Entry the moment the price trades 0.5 above a line it was below (previous close under the line), filled at line + 0.5:
     BUY       above SMP (SML):      stop A - 0.25;      exit when a candle closes below the previous candle's low
     BT1       above T1:             stop T1 - 3;        same exit
     GRAY BUY  above Short SL:       stop B + 1.5;       target BL Up (A + 0.146 R)
     REV-BUY   above DSMP (DSML):    stop DSMP - 13;     target B + 0.5
   One trade at a time per strike, re-entries allowed, entries 9:15 to 3:00, anything open closed at 3:15.
   A candle that touches the stop is a stop; in the entry candle itself only when it CLOSES at or below the stop, because the price
   came up from below the line, so that candle's low was most likely made before the entry (19 Dec 2026). */
window.SMPSTrades=function(c,L,live,S){var T=[],cur=null,n=c.t.length;if(!L||!L.SMP||n<2)return T;
  var K=[['T1','BT1',function(){return L.T1-3},null],['SMP','BUY',function(){return L.A-0.25},null],['SSL','GRAY BUY',function(){return L.B+1.5},'BLU'],['DSMP','REV-BUY',function(){return L.DSMP-13},'B']];
  var tgtOf=function(k){return k==='B'?L.B+0.5:L[k]};
  for(var i=1;i<n;i++){var t=c.t[i],o=c.o[i],h=c.h[i],l=c.l[i],cl=c.c[i];if(h==null||l==null||cl==null)continue;
    if(cur){var g=cur;if(l<=SMPsb(g.stop)){g.exit=SMPsb(g.stop);g.xt=t;g.why='Stop';T.push(g);cur=null}
      else if(g.tg&&h>=tgtOf(g.tg)){g.exit=tgtOf(g.tg);g.xt=t;g.why='Target '+(g.tg==='BLU'?'BL Up':'B');T.push(g);cur=null}
      else if(!g.tg&&cl<c.l[i-1]){g.exit=cl;g.xt=t;g.why='Closed below the last candle';T.push(g);cur=null}
      else if(t>=(S&&S.mcx?'23:30':'14:45')){g.exit=cl;g.xt=t;g.why=(S&&S.mcx?'11:30':'2:45')+' pm close';T.push(g);cur=null}
      if(cur||T.length&&T[T.length-1].xt===t)continue}
    if(cur||(live&&i>=n-1)||t<(S&&S.mcx?'09:00':'09:15')||t>(S&&S.mcx?'22:45':'14:45'))continue;var pc=c.c[i-1];if(pc==null)continue;
    for(var j=0;j<K.length;j++){var lv=L[K[j][0]],px=lv+0.5;if(pc<lv&&h>=px){var en=Math.max(px,o),g2={type:K[j][1],t:t,entry:Math.round(en*100)/100,stop:Math.round(K[j][2]()*100)/100,tg:K[j][3]};
        if(g2.tg&&h>=tgtOf(g2.tg)&&cl>=tgtOf(g2.tg)){g2.exit=tgtOf(g2.tg);g2.xt=t;g2.why='Target';T.push(g2)}
        else if(cl<=SMPsb(g2.stop)){g2.exit=SMPsb(g2.stop);g2.xt=t;g2.why='Stop';T.push(g2)}else cur=g2;break}}}
  if(cur){cur.open=1;cur.now=c.c[n-1];cur.nowt=c.t[n-1];T.push(cur)}return T};
/* Ladder (AK-style climb): buy as the premium climbs up through each line from Base toward Peak and beyond,
   instead of only above the top like SMPS. Rungs ascending: Short SL, Long SL, Peak, SMP, T1, T2, T3.
   Enter when a 5-min candle trades 0.5 above a rung it was below; stop = the rung just beneath; one position at a time,
   re-entries allowed; exit on a close below the last candle's low or at 3:15. Uses the app's Peak / Base. */
window.SMPLadTrades=function(c,L,live,S){var T=[],cur=null,n=c.t.length;if(!L||!L.A||n<2)return T;
  var R=[['SSL',L.SSL],['LSL',L.LSL],['Peak',L.A],['SMP',L.SMP],['T1',L.T1],['T2',L.T2],['T3',L.T3]].filter(function(x){return x[1]!=null&&isFinite(x[1])}).sort(function(a,b){return a[1]-b[1]});
  var below=function(j){return j>0?R[j-1][1]:L.B};
  for(var i=1;i<n;i++){var t=c.t[i],o=c.o[i],h=c.h[i],l=c.l[i],cl=c.c[i];if(h==null||l==null||cl==null)continue;
    if(cur){var g=cur;
      if(l<=SMPsb(g.stop)){g.exit=SMPsb(g.stop);g.xt=t;g.why='Stop';T.push(g);cur=null}
      else if(cl<c.l[i-1]){g.exit=cl;g.xt=t;g.why='Closed below the last candle';T.push(g);cur=null}
      else if(t>=(S&&S.mcx?'23:30':'14:45')){g.exit=cl;g.xt=t;g.why=(S&&S.mcx?'11:30':'2:45')+' pm close';T.push(g);cur=null}
      if(cur||(T.length&&T[T.length-1].xt===t))continue}
    if(cur||(live&&i>=n-1)||t<(S&&S.mcx?'09:00':'09:15')||t>(S&&S.mcx?'22:45':'14:45'))continue;var pc=c.c[i-1];if(pc==null)continue;
    for(var j=0;j<R.length;j++){var nm=R[j][0],lv=R[j][1],px=lv+0.5;if(pc<lv&&h>=px){var en=Math.max(px,o),g2={type:'LAD '+nm,t:t,entry:Math.round(en*100)/100,stop:Math.round(below(j)*100)/100,rung:nm};
        if(cl<=SMPsb(g2.stop)){g2.exit=SMPsb(g2.stop);g2.xt=t;g2.why='Stop';T.push(g2)}else cur=g2;break}}}
  if(cur){cur.open=1;cur.now=c.c[n-1];cur.nowt=c.t[n-1];T.push(cur)}return T};
/* Trend-hold (5th): same entries as SMPS (buy the moment price crosses T1 / SMP / Short SL / DSMP),
   but instead of exiting on the next red candle it STAYS IN and trails the stop up the ladder of levels,
   exiting only when price falls back about two levels. Captures one-way runs. Uses the app's Peak / Base. */
window.SMPTrendTrades=function(c,L,live,S){var T=[],cur=null,n=c.t.length;if(!L||!L.SMP||n<2)return T;
  var EN=[['T1','BT1',L.T1],['SMP','BUY',L.SMP],['SSL','GRAY-BUY',L.SSL],['DSMP','REV-BUY',L.DSMP]];
  var rungs=[L.DSMP,L.B,L.SSL,L.LSL,L.A,L.SMP,L.T1,L.T2,L.T3,L.T4,L.T5].filter(function(v){return v!=null&&isFinite(v)}).sort(function(a,b){return a-b});
  var trail=function(hi){var idx=-1;for(var j=0;j<rungs.length;j++){if(hi>=rungs[j])idx=j;}return idx>=2?rungs[idx-2]:(idx>=1?rungs[idx-1]:(idx===0?rungs[0]-(L.A-L.B)*0.236:null));};
  for(var i=1;i<n;i++){var t=c.t[i],o=c.o[i],h=c.h[i],l=c.l[i],cl=c.c[i];if(h==null||l==null||cl==null)continue;
    if(cur){var g=cur;if(h>g.hi)g.hi=h;var ts=trail(g.hi);if(ts!=null&&ts>g.stop)g.stop=Math.round(ts*100)/100;
      if(l<=SMPsb(g.stop)){g.exit=SMPsb(g.stop);g.xt=t;g.why='Trailing stop';T.push(g);cur=null}
      else if(t>=(S&&S.mcx?'23:30':'14:45')){g.exit=cl;g.xt=t;g.why=(S&&S.mcx?'11:30':'2:45')+' pm close';T.push(g);cur=null}
      if(cur||(T.length&&T[T.length-1].xt===t))continue}
    if(cur||(live&&i>=n-1)||t<(S&&S.mcx?'09:00':'09:15')||t>(S&&S.mcx?'22:45':'14:45'))continue;var pc=c.c[i-1];if(pc==null)continue;
    for(var j=0;j<EN.length;j++){var lv=EN[j][2],px=lv+0.5;if(lv!=null&&pc<lv&&h>=px){var en=Math.max(px,o),ini=trail(h),g2={type:'TREND '+EN[j][1],t:t,entry:Math.round(en*100)/100,hi:h,stop:Math.round((ini!=null?ini:L.B)*100)/100};
        if(l<=SMPsb(g2.stop)){g2.exit=SMPsb(g2.stop);g2.xt=t;g2.why='Trailing stop';T.push(g2)}else cur=g2;break}}}
  if(cur){cur.open=1;cur.now=c.c[n-1];cur.nowt=c.t[n-1];T.push(cur)}return T};
/* Built-in SMPS-KS A / B (from the user's AK chart) for days already checked; a value typed on the chart wins */
window.SMPKS_DEF={'NIFTY|CE|25500|22-12-2026|2026-12-18':{A:279,B:227.25},'NIFTY|CE|25300|22-12-2026|2026-12-18':{A:441.9,B:375.8},'NIFTY|PE|26200|22-12-2026|2026-12-18':{A:597.3,B:542.1}};
window.SMPHIST='https://raw.githubusercontent.com/bharatwajkrish-source/nse-scanner/history/optdays/';window.SMPHC={};
window.SMPhistGet=function(day){if(SMPHC[day])return Promise.resolve(SMPHC[day]);return fetch(SMPHIST+day+'.json').then(function(r){return r.ok?r.json():null}).then(function(j){if(j)SMPHC[day]=j;return j})};
window.SMPstratPanel=function(){var el=document.getElementById('smprep');if(!el)return;var sel=window.SMPSEL||'live';
  var draw=function(days){var td=new Date().toLocaleDateString('en-CA',{timeZone:'Asia/Kolkata'}),opts=[['live','Latest (on screen now)']].concat(days.map(function(d){return [d,d]}));
    var bar='<div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap;margin:0 0 6px"><b>SMP strategies report</b><select id="smprd" style="padding:4px 6px;border-radius:8px;border:1px solid var(--bd)">'+opts.map(function(o){return '<option value="'+o[0]+'"'+(o[0]===sel?' selected':'')+'>'+o[1]+'</option>'}).join('')+'</select><button type="button" id="smprT" style="padding:4px 10px;border-radius:8px;border:1px solid var(--bd);background:#fff">Today</button><button type="button" id="smprW" style="padding:4px 10px;border-radius:8px;border:1px solid var(--bd);background:#fff">Week</button><button type="button" id="smprM" style="padding:4px 10px;border-radius:8px;border:1px solid var(--bd);background:#fff">Month</button><button type="button" id="smpratm" style="padding:4px 10px;border-radius:8px;border:1px solid #6d28d9;background:#f3e8ff;color:#6d28d9;font-weight:600">My strikes (ATM±3 &amp; ±5)</button></div><div style="display:flex;gap:4px;margin:0 0 6px">'+['ALL'].concat(SMPixKeys()).map(function(ix){var on=(window.SMPIDX||'ALL')===ix;return '<button type="button" class="smpitab" data-ix="'+ix+'" style="padding:4px 14px;border-radius:8px;border:1px solid '+(on?'#6d28d9':'var(--bd)')+';background:'+(on?'#6d28d9':'#fff')+';color:'+(on?'#fff':'inherit')+';font-weight:600">'+(ix==='ALL'?'All':SMPixName(ix))+'</button>'}).join('')+'<span class="mut" style="font-size:11px;align-self:center;margin-left:4px">kept ~35 days</span></div>';
    var body=function(h){el.innerHTML=bar+h;var sd=document.getElementById('smprd');if(sd)sd.onchange=function(){window.SMPSEL=sd.value;SMPstratPanel()};['T',1,'Today'].length;[['smprT',1,'today'],['smprW',7,'this week'],['smprM',30,'this month']].forEach(function(x){var btn=document.getElementById(x[0]);if(btn)btn.onclick=function(){period(days,x[1],x[2])}});var ba=document.getElementById('smpratm');if(ba)ba.onclick=function(){atm(days)};[].forEach.call(document.querySelectorAll('.smpitab'),function(tb){tb.onclick=function(){window.SMPIDX=tb.dataset.ix;SMPstratPanel()}})};
    if(sel==='live'){body(SMPstratReport()||'<div class="mut">No option charts loaded yet.</div>');return}
    body('<div class="mut">Loading '+sel+'…</div>');SMPhistGet(sel).then(function(j){body(j?SMPstratReport(j,sel):'<div class="mut">That day could not be loaded.</div>')})};
  var period=function(days,N,label){
    var srcs=[];try{if(window.SMPOPT&&SMPOPT.d&&SMPOPT.d.meta)srcs.push('live')}catch(e){}
    srcs=srcs.concat(days);
    el.innerHTML='<div class="mut">Loading '+label+'…</div>';
    Promise.all(srcs.map(function(x){return x==='live'?Promise.resolve(window.SMPOPT.d):SMPhistGet(x)})).then(function(js){
      var seen={},used=[];
      var dyOf=function(j){var ks=SMPixKeys(),i;for(i=0;i<ks.length;i++){if(j.meta&&j.meta[ks[i]]&&j.meta[ks[i]].day)return j.meta[ks[i]].day}return ((j.meta||{}).NIFTY||(j.meta||{}).SENSEX||{}).day||''};
      js.forEach(function(j){if(!j||!j.meta)return;var dy=dyOf(j);if(!dy||seen[dy])return;seen[dy]=1;used.push(j)});
      used=used.sort(function(a,b){var da=dyOf(a),db=dyOf(b);return da<db?1:-1}).slice(0,N);
      var agg={};SMPixKeys().forEach(function(k){agg[k]={}});var dayN={};
      var _si=window.SMPIDX;window.SMPIDX='ALL';
      used.forEach(function(j){var dy=dyOf(j);dayN[dy]=1;SMPstratReport(j);(window.SMPREPROWS||[]).forEach(function(r){var g=agg[r.idx];if(!g)return;var kk=r.typ+'|'+r.strike,o=g[kk]=g[kk]||{strike:r.strike,typ:r.typ,lot:r.lot,na:0,a:0,nb:0,b:0,nl:0,l:0,ntr:0,trp:0,nk:0,k:0,hask:false};if(o.A==null){o.A=r.A;o.B=r.B}if(o.kA==null&&r.kA!=null){o.kA=r.kA;o.kB=r.kB}o.na+=r.na;o.a+=r.a*r.lot;o.nb+=r.nb;o.b+=r.b*r.lot;o.nl+=(r.nl||0);o.l+=(r.l||0)*r.lot;o.ntr+=(r.ntr||0);o.trp+=(r.trp||0)*r.lot;if(r.k!=null){o.nk+=r.nk;o.k+=r.k*r.lot;o.hask=true}})});
      window.SMPIDX=_si;
      var ndays=Object.keys(dayN).length;
      var rs=function(v){return '<td style="text-align:right;font-weight:700;color:'+(v>=0?'#067a46':'#b03a2e')+'">'+(v>=0?'+':'−')+'₹'+Math.round(Math.abs(v)).toLocaleString('en-IN')+'</td>'};
      var strkByIdx={};used.forEach(function(j){SMPixKeys().forEach(function(ix){Object.keys((j&&j.c)||{}).forEach(function(k){if(k.indexOf(ix+'|')===0){var p=k.split('|');(strkByIdx[ix]=strkByIdx[ix]||{})[p[1]+'|'+p[2]]=1}})})});
      var strkFor=function(ix){var set={};(ix==='ALL'?SMPixKeys():[ix]).forEach(function(k){Object.assign(set,strkByIdx[k]||{});Object.keys(agg[k]||{}).forEach(function(kk){set[kk]=1})});return Object.keys(set).sort(function(a,b){var A=a.split('|'),B=b.split('|');return A[0]!==B[0]?(A[0]==='CE'?-1:1):(+A[1]-+B[1])})};
      var stkOptHtml=function(ix,type){return [['ALL','All strikes']].concat(strkFor(ix).filter(function(k){return !type||type==='ALL'||k.indexOf(type+'|')===0}).map(function(k){var a=k.split('|');return [k,a[1]+' '+a[0]]}))};
      var picksFor=function(ix){var pk=window.SMPPICK||{};return strkFor(ix).map(function(k){var a=k.split('|');return '<label style="font-size:12px;white-space:nowrap;margin-right:2px"><input type="checkbox" data-pick="'+k+'"'+(pk[k]?' checked':'')+'> '+a[1]+' '+a[0]+'</label>'}).join('')};
      var STRATS=[['smp','SMP',function(o){return o.na},function(o){return o.a},function(o){return true}],['smps','SMPS',function(o){return o.nb},function(o){return o.b},function(o){return true}],['lad','Ladder',function(o){return o.nl},function(o){return o.l},function(o){return true}],['trend','Trend',function(o){return o.ntr},function(o){return o.trp},function(o){return true}]];
      var tbl=function(idx,nm,fS,fStrat,fType){var g=agg[idx],pk=window.SMPPICK||{},pkeys=Object.keys(pk).filter(function(p){return pk[p]}),ks=Object.keys(g).filter(function(k){return pkeys.length?pk[k]:((fS==='ALL'||k===fS)&&(!fType||fType==='ALL'||k.indexOf(fType+'|')===0))});if(!ks.length)return '';
        ks.sort(function(a,b){var A=g[a],B=g[b];return A.typ!==B.typ?(A.typ==='CE'?-1:1):A.strike-B.strike});
        var cols=STRATS.filter(function(s){return !fStrat||fStrat==='ALL'||s[0]===fStrat}),showKS=false;
        var Tsum={};cols.forEach(function(s){Tsum[s[0]]=0});ks.forEach(function(k){cols.forEach(function(s){Tsum[s[0]]+=s[3](g[k])})});
        var abc=function(a,b){return a==null?'<td class="mut" style="text-align:right">-</td>':'<td style="text-align:right;white-space:nowrap">'+Number(a).toFixed(1)+' / '+Number(b).toFixed(1)+'</td>'};
        var ttl=nm+' · '+(cols.length===1?cols[0][1]:'SMP strategies')+' · '+label;
        return '<div style="font-weight:700;margin:8px 0 2px">'+ttl+' ('+ndays+' day'+(ndays>1?'s':'')+')</div>'
          +'<table data-share-title="'+ttl+'" style="width:100%;border-collapse:collapse;font-size:12px"><tr style="color:#666;text-align:right"><th style="text-align:left">Strike</th><th style="text-align:right">Peak / Base</th>'+(showKS?'<th style="text-align:right">Peak / Base (KS)</th>':'')+cols.map(function(s){return '<th>'+s[1]+'</th><th>'+s[1]+' ₹</th>'}).join('')+'</tr>'
          +ks.map(function(k){var o=g[k];return '<tr style="border-top:1px solid #eee"><td>'+o.strike+' '+o.typ+'</td>'+abc(o.A,o.B)+(showKS?abc(o.kA,o.kB):'')+cols.map(function(s){var has=s[4](o);return '<td style="text-align:right">'+(has?s[2](o):'-')+'</td>'+(has?rs(s[3](o)):'<td class="mut" style="text-align:right">-</td>')}).join('')+'</tr>'}).join('')
          +'<tr style="border-top:2px solid #ccc;font-weight:700"><td>Total</td><td></td>'+(showKS?'<td></td>':'')+cols.map(function(s){return '<td></td>'+rs(Tsum[s[0]])}).join('')+'</table>'};
      var render=function(){var fI=(document.getElementById('pfidx')||{}).value||'ALL',fS=(document.getElementById('pfstk')||{}).value||'ALL',fStrat=(document.getElementById('pfstrat')||{}).value||'ALL',fType=(document.getElementById('pftype')||{}).value||'ALL';
        var ixs=fI==='ALL'?SMPixKeys():[fI];
        var body=ixs.map(function(ix){return tbl(ix,SMPixName(ix),fS,fStrat,fType)}).join('')||'<div class="mut">No trades for this filter.</div>';
        if(fStrat!=='ALL'&&fS!=='ALL'&&used.length===1&&window.SMPstratDetail){body+=ixs.map(function(ix){return SMPstratDetail(used[0],ix+'|'+fS,fStrat)}).join('')}
        if(fS!=='ALL'&&window.SMPopenMock){used.forEach(function(dd){body+=ixs.map(function(ix){return SMPopenMock(dd,ix+'|'+fS)}).join('')})}
        document.getElementById('pfbody').innerHTML=body};
      var sel=function(id,cur,list){return '<select id="'+id+'" style="padding:4px 6px;border-radius:8px;border:1px solid var(--bd)">'+list.map(function(o){return '<option value="'+o[0]+'"'+(o[0]===cur?' selected':'')+'>'+o[1]+'</option>'}).join('')+'</select>'};
      window.SMPPICK={};
      var pickBox='<details style="margin:0 0 6px"><summary style="cursor:pointer;color:#6d28d9;font-size:12px;user-select:none">\u2611 Pick strikes to combine (tick a Call &amp; a Put, then only those show)</summary><div id="pfpicks" style="display:flex;flex-wrap:wrap;gap:4px 12px;max-height:150px;overflow:auto;padding:6px;border:1px solid var(--bd);border-radius:8px;margin-top:4px">'+picksFor(window.SMPIDX||'ALL')+'</div><button type="button" id="pfpickclr" style="margin-top:4px;padding:3px 10px;border-radius:8px;border:1px solid var(--bd);background:#fff;font-size:12px">Clear ticks</button></details>';
      el.innerHTML='<div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap;margin:0 0 6px"><b>SMP strategies · '+label+'</b><button type="button" id="smprb" style="padding:4px 10px;border-radius:8px;border:1px solid var(--bd);background:#fff">◀ Back</button></div>'
        +(used.length?'<div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap;margin:0 0 6px">Index '+sel('pfidx',(window.SMPIDX||'ALL'),[['ALL','All']].concat(window.SMPINDICES))+' Type '+sel('pftype','ALL',[['ALL','Call + Put'],['CE','Call (CE)'],['PE','Put (PE)']])+' Strike '+sel('pfstk','ALL',stkOptHtml(window.SMPIDX||'ALL'))+' Strategy '+sel('pfstrat','ALL',[['ALL','All strategies'],['smp','SMP'],['smps','SMPS'],['lad','Ladder'],['trend','Trend']])+'</div>'+pickBox+'<div id="pfbody"></div><div class="mut" style="font-size:11px;margin-top:4px">₹ = 1 lot per strike, summed over '+ndays+' day'+(ndays>1?'s':'')+'.</div>':'<div class="mut">No saved days in this range yet.</div>');
      var bb=document.getElementById('smprb');if(bb)bb.onclick=function(){SMPstratPanel()};
      var fi=document.getElementById('pfidx'),fs=document.getElementById('pfstk'),fst=document.getElementById('pfstrat');
      var rebuildStk=function(){var ix=(fi&&fi.value)||'ALL',ty=(document.getElementById('pftype')||{}).value||'ALL';if(fs)fs.innerHTML=stkOptHtml(ix,ty).map(function(o){return '<option value="'+o[0]+'">'+o[1]+'</option>'}).join('')};
      var attachPicks=function(){Array.prototype.forEach.call(el.querySelectorAll('[data-pick]'),function(cb){cb.onchange=function(){window.SMPPICK=window.SMPPICK||{};var k=cb.getAttribute('data-pick');if(cb.checked)window.SMPPICK[k]=true;else delete window.SMPPICK[k];render()}})};
      if(fi)fi.onchange=function(){window.SMPPICK={};var pp=document.getElementById('pfpicks');if(pp)pp.innerHTML=picksFor(fi.value||'ALL');rebuildStk();attachPicks();render()};if(fs)fs.onchange=render;if(fst)fst.onchange=render;var fty=document.getElementById('pftype');if(fty)fty.onchange=function(){rebuildStk();render()};
      attachPicks();var pclr=document.getElementById('pfpickclr');if(pclr)pclr.onclick=function(){window.SMPPICK={};Array.prototype.forEach.call(el.querySelectorAll('[data-pick]'),function(cb){cb.checked=false});render()};
      if(used.length)render()})};
  var atm=function(days){
    var show=function(D2,ttl){
      var sel2=function(id,list,cur){return '<select id="'+id+'" style="padding:4px 6px;border-radius:8px;border:1px solid var(--bd)">'+list.map(function(o){return '<option value="'+o[0]+'"'+(o[0]===cur?' selected':'')+'>'+o[1]+'</option>'}).join('')+'</select>'};
      var head=bar()+'<div style="font-weight:700;margin:2px 0 2px">My strikes — ATM±3 &amp; ATM±5, Calls and Puts</div>'
        +'<div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap;margin:0 0 6px">Index '+sel2('mfidx',[['ALL','All']].concat(window.SMPINDICES),(window.SMPIDX||'ALL'))+' Strike '+sel2('mfstk',[['ALL','Strike 3 + 5'],['3','Strike 3 only'],['5','Strike 5 only']],'ALL')+'</div><div id="mfbody"></div>';
      el.innerHTML=head;bind(days);
      var draw=function(){var fi=(document.getElementById('mfidx')||{}).value||'ALL',fs=(document.getElementById('mfstk')||{}).value||'ALL';
        var keys=[];(fi==='ALL'?SMPixKeys():[fi]).forEach(function(key){var m=D2.meta&&D2.meta[key];if(!m||!m.atm)return;var a=m.atm,gr=[];
          if(fs==='ALL'||fs==='3')gr.push(['CE',a-200],['PE',a+200]);if(fs==='ALL'||fs==='5')gr.push(['CE',a-400],['PE',a+400]);
          gr.forEach(function(x){keys.push(key+'|'+x[0]+'|'+x[1])})});
        document.getElementById('mfbody').innerHTML=SMPstratReport(D2,ttl,keys)||'<div class="mut">No trades on those strikes that day.</div>'};
      var a=document.getElementById('mfidx'),c=document.getElementById('mfstk');if(a)a.onchange=draw;if(c)c.onchange=draw;draw()};
    if(sel==='live'){var D2=window.SMPOPT&&SMPOPT.d;if(!D2||!D2.meta){el.innerHTML=bar()+'<div class="mut">No data for that day.</div>';bind(days);return false}show(D2,null)}
    else{el.innerHTML='<div class="mut">Loading '+sel+'…</div>';SMPhistGet(sel).then(function(j){if(!j||!j.meta){el.innerHTML=bar()+'<div class="mut">No data for that day.</div>';bind(days);return}show(j,sel)})}};
  var bar=function(){return '<div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap;margin:0 0 6px"><b>SMP strategies report</b> <button type="button" id="smprback" style="padding:4px 10px;border-radius:8px;border:1px solid var(--bd);background:#fff">◀ Full report</button></div>'};
  var bind=function(days){var bb=document.getElementById('smprback');if(bb)bb.onclick=function(){SMPstratPanel()}};
  if(window.SMPHDAYS){draw(SMPHDAYS);return}
  fetch(SMPHIST+'index.json?'+Math.floor(Date.now()/600000)).then(function(r){return r.ok?r.json():{days:{}}}).catch(function(){return {days:{}}}).then(function(ix){window.SMPHDAYS=Object.keys(ix.days||{}).sort().reverse();draw(SMPHDAYS)})};
window.SMPstratReport=function(Dx,ttl,only){var D=Dx||(window.SMPOPT&&SMPOPT.d),ONLY=only&&only.map?only:null;if(!D||!D.c||!D.lv)return '';var MAN={};try{MAN=JSON.parse(localStorage.getItem('smp-ab')||'{}')}catch(e){}
  var fm=function(v){return (v>=0?'+':'')+Number(v).toFixed(2)},rows=[],T={smp:0,smps:0,lad:0,trend:0,ks:0},td=new Date().toLocaleDateString('en-CA',{timeZone:'Asia/Kolkata'});
  SMPixKeys().filter(function(key){return !window.SMPIDX||window.SMPIDX==='ALL'||window.SMPIDX===key}).forEach(function(key){var m=(D.meta||{})[key];if(!m)return;var live=!(m.day&&m.day<td),lot=SMPLOT[key]||1,S=SMPses(key);
    Object.keys(D.c).filter(function(k){return k.indexOf(key+'|')===0}).sort().forEach(function(k){if(ONLY&&ONLY.indexOf(k)<0)return;var L0=D.lv[k];if(!L0||!L0.A)return;var L=SMPlvl(L0.A,L0.B),p=k.split('|'),c=optDedup(D.c[k]),c5=optDedup((D.c5||{})[k]);
      var a=SMPlvTrades(c,L,live,S),b=SMPSTrades(c5&&c5.t&&c5.t.length>1?c5:c,L,live,S),lad=SMPLadTrades(c5&&c5.t&&c5.t.length>1?c5:c,L,live,S),tr=SMPTrendTrades(c5&&c5.t&&c5.t.length>1?c5:c,L,live,S),mn=MAN[k+'|'+(m.expiry||'')+'|'+(m.day||'')]||MAN[k+'|'+(m.expiry||'')]||SMPKS_DEF[k+'|'+(m.expiry||'')+'|'+(m.day||'')],kt=null;
      if(mn&&mn.A>mn.B)kt=SMPSTrades(c5&&c5.t&&c5.t.length>1?c5:c,SMPlvl(mn.A,mn.B),live,S);
      var sum=function(X){return X.reduce(function(s,g){return s+((g.open?g.now:g.exit)-g.entry)-SMPfp(g.entry,lot)},0)};if(!a.length&&!b.length&&!lad.length&&!tr.length&&!(kt&&kt.length))return;
      var r={nm:SMPixName(key)+' '+p[2]+' '+p[1],idx:key,strike:+p[2],typ:p[1],lot:lot,A:L0.A,B:L0.B,kA:(mn&&mn.A>mn.B?mn.A:null),kB:(mn&&mn.A>mn.B?mn.B:null),a:sum(a),na:a.length,b:sum(b),nb:b.length,l:sum(lad),nl:lad.length,trp:sum(tr),ntr:tr.length,k:kt?sum(kt):null,nk:kt?kt.length:0};T.smp+=r.a*lot;T.smps+=r.b*lot;T.lad+=r.l*lot;T.trend+=r.trp*lot;if(kt)T.ks+=r.k*lot;rows.push(r)})});
  window.SMPREPT={smp:T.smp,smps:T.smps,lad:T.lad,trend:T.trend,ks:T.ks,n:rows.length};window.SMPREPROWS=rows;
  if(!rows.length)return '<div class="mut" style="margin:4px 0 10px">No SMP-strategy trades for this day.</div>';var day=((D.meta||{}).NIFTY||{}).day||'',cl=function(v){return v==null?'<td class="mut">-</td>':'<td style="text-align:right;color:'+(v>=0?'#067a46':'#b03a2e')+'">'+fm(v)+'</td>'},rs=function(v){return '<td style="text-align:right;font-weight:700;color:'+(v>=0?'#067a46':'#b03a2e')+'">'+(v>=0?'+':'−')+'₹'+Math.round(Math.abs(v)).toLocaleString('en-IN')+'</td>'};
  return '<div style="margin:0 0 10px">'
    +'<table data-share-title="SMP strategies · '+day+'" style="width:100%;border-collapse:collapse;font-size:12px;margin-top:4px"><tr style="color:#666;text-align:right"><th style="text-align:left">Strike</th><th style="text-align:right">Peak / Base</th><th>SMP trades</th><th>SMP pts</th><th>SMPS trades</th><th>SMPS pts</th><th>Ladder trades</th><th>Ladder pts</th><th>Trend trades</th><th>Trend pts</th></tr>'
    +rows.map(function(r){var ab=function(a,b){return a==null?'<td class="mut" style="text-align:right">-</td>':'<td style="text-align:right;white-space:nowrap">'+Number(a).toFixed(1)+' / '+Number(b).toFixed(1)+'</td>'};return '<tr style="border-top:1px solid #eee"><td>'+r.nm+'</td>'+ab(r.A,r.B)+'<td style="text-align:right">'+r.na+'</td>'+cl(r.a)+'<td style="text-align:right">'+r.nb+'</td>'+cl(r.b)+'<td style="text-align:right">'+r.nl+'</td>'+cl(r.l)+'<td style="text-align:right">'+r.ntr+'</td>'+cl(r.trp)+'</tr>'}).join('')
    +'<tr style="border-top:2px solid #ccc;font-weight:700"><td>Total (₹, 1 lot each)</td><td></td><td></td>'+rs(T.smp)+'<td></td>'+rs(T.smps)+'<td></td>'+rs(T.lad)+'<td></td>'+rs(T.trend)+'</tr></table>'
    +'<div class="mut" style="font-size:11px;margin-top:3px">Both Call and Put strikes are listed together. SMP = our level rules · SMPS = entries the moment the price crosses a line, using the Peak / Base · Ladder = AK-style, buys climbing up through each line from Base to Peak · Trend = SMPS entries but stays in with a trailing stop (rides one-way moves). Worked out from the option charts\' candles; nothing is ordered.</div></div>'};
/* Trade-by-trade detail for ONE strategy on ONE strike (entry/exit time & price, points, P&L, margin, return %). */
/* target lines for a trade chart, from a SMPlvl() levels object */
window.SMPtgtLines=function(L){var o=[];
  [['DSMP','DSMP','#b45309'],['Base','B','#9ca3af'],['Short SL','SSL','#6b7280'],['Long SL','LSL','#ea580c'],['Peak','A','#9ca3af'],['SMP','SMP','#6d28d9'],['T1','T1','#0e7490'],['T2','T2','#0e7490'],['T3','T3','#0e7490'],['T4','T4','#0e7490'],['T5','T5','#0e7490'],['T6','T6','#0e7490']].forEach(function(x){var y=L[x[1]];if(y!=null&&isFinite(y))o.push({y:y,n:x[0],col:x[2],dot:(x[0]==='Short SL'||x[0]==='Long SL')?1:0})});
  return o};
/* collapsible candle chart with target levels + this strategy's entry (▲) / exit (▼) markers */
window.SMPtradeChart=function(c,L,trades,key,title,extra){if(!c||!c.t||!c.t.length)return '';trades=trades||[];
  var hh=c.h.filter(function(v){return v!=null}),lv=SMPtgtLines(L);
  if(extra)lv=lv.concat(extra.filter(function(x){return x&&x.y!=null&&isFinite(x.y)}));
  if(hh.length)lv=lv.concat([{y:Math.max.apply(null,hh),n:'Day high',col:'#067a46'}]);
  var marks=[];trades.forEach(function(g){marks.push({t:g.t,k:'buy',l:String(g.type||'Buy').replace('Re-buy ','Re ').slice(0,14)});if(!g.open&&g.xt)marks.push({t:g.xt,k:'sell',l:'Exit'})});
  return '<details style="margin:4px 0"><summary style="cursor:pointer;font-weight:600;font-size:12px;color:#6d28d9">📈 Chart with target levels'+(title?' — '+title:'')+'</summary><div style="margin-top:4px">'+SMPchart(c,lv,marks,key)+'</div></details>'};
window.SMPstratDetail=function(D,keyFull,strat){if(!D||!D.c||!D.lv)return '';var L0=D.lv[keyFull];if(!L0||!L0.A)return '';
  var p=keyFull.split('|'),key=p[0],ty=p[1],st=p[2],m=(D.meta||{})[key]||{},lot=SMPLOT[key]||1,td=new Date().toLocaleDateString('en-CA',{timeZone:'Asia/Kolkata'}),live=!(m.day&&m.day<td);
  var c=optDedup(D.c[keyFull]),c5=optDedup((D.c5||{})[keyFull]),c5u=(c5&&c5.t&&c5.t.length>1?c5:c),L=SMPlvl(L0.A,L0.B),Lc=L,trades;
  if(strat==='smp')trades=SMPlvTrades(c,L,live);
  else if(strat==='smps')trades=SMPSTrades(c5u,L,live);
  else if(strat==='lad')trades=SMPLadTrades(c5u,L,live);
  else if(strat==='trend')trades=SMPTrendTrades(c5u,L,live);
  else if(strat==='ks'){var MAN={};try{MAN=JSON.parse(localStorage.getItem('smp-ab')||'{}')}catch(e){}var mn=MAN[keyFull+'|'+(m.expiry||'')]||SMPKS_DEF[keyFull+'|'+(m.expiry||'')+'|'+(m.day||'')];if(!mn||!(mn.A>mn.B))return '<div class="mut" style="font-size:12px;margin-top:6px">No Peak / Base set for this strike, so SMPS-KS has no trades. Set it on the option chart.</div>';Lc=SMPlvl(mn.A,mn.B);trades=SMPSTrades(c5u,Lc,live)}
  else return '';
  var SN={smp:'SMP',smps:'SMPS',lad:'Ladder',trend:'Trend',ks:'SMPS-KS'}[strat]||strat,nm=SMPixName(key)+' '+st+' '+ty;
  if(!trades||!trades.length)return '<div class="mut" style="font-size:12px;margin-top:6px">No '+SN+' trades on '+nm+' that day.</div>';
  var fm=function(v){return Number(v).toLocaleString('en-IN',{maximumFractionDigits:2})},tot=0;
  var rows=trades.map(function(g,i){var px=g.open?g.now:g.exit,pts=px-g.entry,net=pts-SMPfp(g.entry,lot),pnl=net*lot,margin=g.entry*lot,ret=g.entry?net/g.entry*100:0;tot+=pnl;var col=net>=0?'#067a46':'#b03a2e';
    return '<tr style="border-top:1px solid #eee"><td>'+(i+1)+'</td><td>'+g.type+'</td><td>'+g.t+'</td><td style="text-align:right">'+fm(g.entry)+'</td><td>'+(g.open?'open':g.xt)+'</td><td style="text-align:right">'+fm(px)+(g.open?' now'+(g.nowt?' · '+g.nowt:''):'')+'</td><td style="text-align:right;color:'+col+'">'+(pts>=0?'+':'')+fm(pts)+'</td><td style="text-align:right;font-weight:700;color:'+col+'">'+(pnl>=0?'+':'−')+'₹'+Math.round(Math.abs(pnl)).toLocaleString('en-IN')+'</td><td style="text-align:right">₹'+Math.round(margin).toLocaleString('en-IN')+'</td><td style="text-align:right;color:'+col+'">'+(ret>=0?'+':'')+ret.toFixed(1)+'%</td></tr>'}).join('');
  var ttl=nm+' · '+SN+' trades · '+(m.day||td);
  return '<div style="font-weight:700;margin:12px 0 2px">'+ttl+' ('+trades.length+' trade'+(trades.length>1?'s':'')+')</div><div class="tw"><table data-share-title="'+ttl+'" style="width:100%;border-collapse:collapse;font-size:12px"><tr style="color:#666;text-align:right"><th style="text-align:left">#</th><th style="text-align:left">Type</th><th style="text-align:left">In</th><th>Entry</th><th style="text-align:left">Out</th><th>Exit</th><th>Diff pts</th><th>P&amp;L ₹</th><th>Margin ₹</th><th>Return %</th></tr>'+rows+'<tr style="border-top:2px solid #ccc;font-weight:700"><td colspan="7">Total</td><td style="text-align:right;color:'+(tot>=0?'#067a46':'#b03a2e')+'">'+(tot>=0?'+':'−')+'₹'+Math.round(Math.abs(tot)).toLocaleString('en-IN')+'</td><td></td><td></td></tr></table></div><div class="mut" style="font-size:11px;margin-top:2px">In / Out = entry &amp; exit time · Diff = exit − entry points · Margin = entry premium × '+lot+' (1 lot) · Return % = net points ÷ entry premium. Open trades use the latest premium. '+(SMPFR.on?'After friction ('+SMPFR.spreadPct+'% + '+SMPFR.slip+' + ₹'+SMPFR.costRs+'/trade).':'Friction off (gross).')+'</div>'+SMPtradeChart(strat==='smp'?c:c5u,Lc,trades,'sd:'+keyFull+':'+strat);};
/* Effective Peak/Base for a strike: the values you typed (smp-ab) if set, else the app's automatic ones. */
window.SMPeffLv=function(D,keyFull){var L0=(D.lv||{})[keyFull];if(!L0||!L0.A)return null;var key=keyFull.split('|')[0],m=(D.meta||{})[key]||{},A={};try{A=JSON.parse(localStorage.getItem('smp-ab')||'{}')}catch(e){}var MAN=A[keyFull+'|'+(m.expiry||'')+'|'+(m.day||'')]||A[keyFull+'|'+(m.expiry||'')];if(MAN&&MAN.A>MAN.B)return {A:MAN.A,B:MAN.B,manual:true};return {A:L0.A,B:L0.B,manual:false}};
/* "If bought at the open" mock: entry = opening premium; shows the profit if sold at each line above the open,
   and whether the premium actually reached that line today. Peak/Base you set or automatic. Hindsight only, no orders. */
window.SMPopenMock=function(D,keyFull){if(!D||!D.c||!D.lv)return '';var L0=D.lv[keyFull];if(!L0||!L0.A)return '';
  var p=keyFull.split('|'),key=p[0],ty=p[1],st=p[2],m=(D.meta||{})[key]||{},lot=SMPLOT[key]||1,td=new Date().toLocaleDateString('en-CA',{timeZone:'Asia/Kolkata'}),AB=SMPeffLv(D,keyFull)||{A:L0.A,B:L0.B,manual:false},L=SMPlvl(AB.A,AB.B);
  var c5=optDedup((D.c5||{})[keyFull]),c=(c5&&c5.t&&c5.t.length>1?c5:optDedup(D.c[keyFull]));if(!c||!c.t||!c.t.length)return '';
  var open=c.o[0],openT=c.t[0],hi=Math.max.apply(null,c.h),hiT=c.t[c.h.indexOf(hi)];
  var nm=SMPixName(key)+' '+st+' '+ty,fm=function(v){return Number(v).toLocaleString('en-IN',{maximumFractionDigits:2})},rM=function(v){return '₹'+Math.round(v).toLocaleString('en-IN')};
  var lines=[['Short SL',L.SSL,'#6b7280'],['Base',L.B,'#9ca3af'],['Long SL',L.LSL,'#ea580c'],['Peak',L.A,'#9ca3af'],['SMP',L.SMP,'#6d28d9'],['T1',L.T1,'#0e7490'],['T2',L.T2,'#0e7490'],['T3',L.T3,'#0e7490'],['T4',L.T4,'#0e7490'],['T5',L.T5,'#0e7490'],['T6',L.T6,'#0e7490']];
  var up=lines.filter(function(l){return l[1]!=null&&isFinite(l[1])&&l[1]>open}).sort(function(a,b){return a[1]-b[1]});
  var reach=function(v){for(var i=0;i<c.t.length;i++)if(c.h[i]!=null&&c.h[i]>=v)return c.t[i];return null};
  var ttl=nm+' · if bought at the open ('+fm(open)+') · '+(m.day||td);
  var head='<div style="font-weight:700;margin:12px 0 2px">'+ttl+'</div><div class="mut" style="font-size:12px;margin-bottom:2px">Peak <b>'+fm(AB.A)+'</b> / Base <b>'+fm(AB.B)+'</b> '+(AB.manual?'<span style="color:#6d28d9">(your values)</span>':'(automatic)')+' · Open premium <b>'+fm(open)+'</b> at '+openT+' · day high <b>'+fm(hi)+'</b> at '+hiT+'. Best case (sold at the high): <b style="color:#067a46">+'+fm(hi-open)+' pts = +'+rM((hi-open)*lot)+'</b> on 1 lot ('+lot+').</div>';
  if(!up.length)return head+'<div class="mut" style="font-size:12px">The open premium was already above every line, so there were no upside lines to pass.</div>';
  var body=up.map(function(l){var rt=reach(l[1]),pts=l[1]-open,prof=pts*lot;return '<tr style="border-top:1px solid #eee"><td style="white-space:nowrap"><span style="display:inline-block;width:10px;height:10px;border-radius:2px;background:'+l[2]+';margin-right:6px;vertical-align:middle"></span>'+l[0]+'</td><td style="text-align:right">'+fm(l[1])+'</td><td style="text-align:right;color:#067a46">+'+fm(pts)+'</td><td style="text-align:right;font-weight:700;color:#067a46">+'+rM(prof)+'</td><td style="text-align:center">'+(rt?'<span style="color:#067a46">✓ '+rt+'</span>':'<span class="mut">✗ not reached</span>')+'</td></tr>'}).join('');
  return head+'<div class="tw"><table data-share-title="'+ttl+'" style="width:100%;border-collapse:collapse;font-size:12px"><tr style="color:#666"><th style="text-align:left">Sell at line</th><th style="text-align:right">Premium</th><th style="text-align:right">Gain pts</th><th style="text-align:right">Profit ₹</th><th>Reached?</th></tr>'+body+'</table></div><div class="mut" style="font-size:11px;margin-top:2px">Mock only: buy at the open premium, sell when the premium reaches each line (automatic Peak/Base). ✓ = the premium actually touched that line today, with the time. Ignores brokerage/slippage; nothing is ordered.</div>';};
/* Realistic open run: buy at the open, trail the stop up the lines, stop out on a pullback to a line,
   then reverse-buy when the premium crosses up through a line again. Repeats to 3:15. Automatic Peak/Base. */
/* open-buy trade computation, shared by SMPopenRun (one strike) and SMPbothPanel (one merged statement) */
window.SMPopenTrades=function(D,keyFull){if(!D||!D.c||!D.lv)return null;var L0=D.lv[keyFull];if(!L0||!L0.A)return null;
  var p=keyFull.split('|'),key=p[0],ty=p[1],st=p[2],m=(D.meta||{})[key]||{},lot=SMPLOT[key]||1,td=new Date().toLocaleDateString('en-CA',{timeZone:'Asia/Kolkata'}),AB=SMPeffLv(D,keyFull)||{A:L0.A,B:L0.B,manual:false},L=SMPlvl(AB.A,AB.B);
  var c5=optDedup((D.c5||{})[keyFull]),c=(c5&&c5.t&&c5.t.length>1?c5:optDedup(D.c[keyFull]));if(!c||!c.t||!c.t.length)return null;
  var R=[['DSMP',L.DSMP],['Base',L.B],['Short SL',L.SSL],['Long SL',L.LSL],['Peak',L.A],['SMP',L.SMP],['T1',L.T1],['T2',L.T2],['T3',L.T3],['T4',L.T4],['T5',L.T5],['T6',L.T6]].filter(function(x){return x[1]!=null&&isFinite(x[1])}).sort(function(a,b){return a[1]-b[1]});
  var floor=R.length?R[0][1]-(L.A-L.B)*0.236:0,belowIdx=function(price){var idx=-1;for(var j=0;j<R.length;j++){if(R[j][1]<price)idx=j}return idx};
  var n=c.t.length,trades=[],cur=null,started=false,rearm=true,needBelow=null,S=SMPses(key);
  var afterStop=function(si){if(si<0){needBelow=null;rearm=false;return}var vs=R[si][1],vd=si>0?R[si-1][1]:floor,gap=vs-vd;needBelow=vs-0.3*gap;rearm=false};
  for(var i=0;i<n;i++){var t=c.t[i],o=c.o[i],h=c.h[i],l=c.l[i],cl=c.c[i];if(h==null||l==null||cl==null)continue;
    if(cur){
      if(l<=SMPsb(cur.stop)){cur.exit=SMPsb(cur.stop);cur.xt=t;cur.why='Stop hit '+(cur.stopName||'line');trades.push(cur);afterStop(cur.stopIdx!=null?cur.stopIdx:belowIdx(cur.stop));cur=null}  // touch-based: the premium dipped to the stop this candle
      else if(t>=(S.mcx?S.c:'14:45')){cur.exit=cl;cur.xt=t;cur.why=(S.mcx?S.lbl:'2:45')+' close';trades.push(cur);rearm=false;needBelow=null;cur=null}
      else{if(h>cur.hi)cur.hi=h;for(var kk=R.length-1;kk>=0;kk--){if(cl>=R[kk][1]){if(R[kk][1]>cur.stop){cur.stop=R[kk][1];cur.stopName=R[kk][0];cur.stopIdx=kk}break}}var _f50=(cur.entry+cur.hi)/2;if(cur.hi>=cur.entry*1.08&&_f50>cur.stop){cur.stop=_f50;cur.stopName='50% lock'}}  // survived: climb the stop on the close for the next candle; profit-lock arms at +8%
      if(cur||(trades.length&&trades[trades.length-1].xt===t))continue}
    if(cur||t<(S.mcx?S.o:'09:15')||t>(S.mcx?S.e:'14:45'))continue;
    if(!started){started=true;var bi0=belowIdx(Math.min(o,l)),g={type:'Open buy',t:t,entry:Math.round(o*100)/100,hi:h,stop:Math.round((bi0>=0?R[bi0][1]:floor)*100)/100,stopName:bi0>=0?R[bi0][0]:'floor',stopIdx:bi0};
      if(l<=SMPsb(g.stop)){g.exit=SMPsb(g.stop);g.xt=t;g.why='Stop at '+g.stopName;trades.push(g);afterStop(bi0)}else cur=g;continue}
    if(!rearm){if(needBelow==null||l<=needBelow)rearm=true;else continue}
    var pc=c.c[i-1];if(pc==null)continue;
    for(var j=0;j<R.length;j++){var lv=R[j][1],px=lv+0.5;if(pc<lv&&h>=px){var en=Math.max(px,o),g2={type:'Re-buy '+R[j][0],t:t,entry:Math.round(en*100)/100,hi:h,stop:Math.round((j>0?R[j-1][1]:floor)*100)/100,stopName:j>0?R[j-1][0]:'floor',stopIdx:j-1};
      if(l<=SMPsb(g2.stop)){g2.exit=SMPsb(g2.stop);g2.xt=t;g2.why='Stop at '+g2.stopName;trades.push(g2);afterStop(j-1)}else cur=g2;break}}}
  if(cur){cur.open=1;cur.now=c.c[n-1];cur.nowt=c.t[n-1];trades.push(cur)}
  return {trades:trades,lot:lot,c:c,L:L,key:key,ty:ty,st:st,m:m,td:td,nm:SMPixName(key)+' '+st+' '+ty};};
window.SMPopenRun=function(D,keyFull){var R0=SMPopenTrades(D,keyFull);if(!R0)return '';
  var trades=R0.trades,lot=R0.lot,c=R0.c,L=R0.L,m=R0.m,td=R0.td;
  var nm=R0.nm,fm=function(v){return Number(v).toLocaleString('en-IN',{maximumFractionDigits:2})},tot=0,ttl=nm+' · open buy with stops & re-buys · '+(m.day||td);
  if(!trades.length)return '<div style="font-weight:700;margin:12px 0 2px">'+ttl+'</div><div class="mut" style="font-size:12px">No trades (no candles after the open).</div>';
  var rows=trades.map(function(g,i){var px=g.open?g.now:g.exit,pts=px-g.entry,net=pts-SMPfp(g.entry,lot),pnl=net*lot;tot+=pnl;var col=net>=0?'#067a46':'#b03a2e';
    return '<tr style="border-top:1px solid #eee"><td>'+(i+1)+'</td><td>'+g.type+'</td><td>'+g.t+'</td><td style="text-align:right">'+fm(g.entry)+'</td><td>'+(g.open?'open':g.xt)+'</td><td style="text-align:right">'+fm(px)+(g.open?' now'+(g.nowt?' · '+g.nowt:''):'')+'</td><td style="text-align:right;color:'+col+'">'+(pts>=0?'+':'')+fm(pts)+'</td><td style="text-align:right;font-weight:700;color:'+col+'">'+(pnl>=0?'+':'−')+'₹'+Math.round(Math.abs(pnl)).toLocaleString('en-IN')+'</td><td style="text-align:right">₹'+Math.round(g.entry*lot).toLocaleString('en-IN')+'</td><td style="text-align:right;font-weight:700;color:'+col+'">'+(net>=0?'+':'')+(g.entry?(net/g.entry*100).toFixed(1):'0.0')+'%</td><td class="mut" style="font-size:11px">'+(g.open?'riding · stop '+(g.stopName||'')+' '+fm(g.stop):g.why)+'</td></tr>'}).join('');
  return '<div style="font-weight:700;margin:12px 0 2px">'+ttl+' ('+trades.length+' trade'+(trades.length>1?'s':'')+')</div><div class="tw"><table data-share-title="'+ttl+'" style="width:100%;border-collapse:collapse;font-size:12px"><tr style="color:#666;text-align:right"><th style="text-align:left">#</th><th style="text-align:left">Type</th><th style="text-align:left">In</th><th>Entry</th><th style="text-align:left">Out</th><th>Exit</th><th>Diff pts</th><th>P&amp;L ₹</th><th>Margin ₹</th><th>Return %</th><th style="text-align:left">Result</th></tr>'+rows+'<tr style="border-top:2px solid #ccc;font-weight:700"><td colspan="7">Total</td><td style="text-align:right;color:'+(tot>=0?'#067a46':'#b03a2e')+'">'+(tot>=0?'+':'−')+'₹'+Math.round(Math.abs(tot)).toLocaleString('en-IN')+'</td><td></td><td></td><td></td></tr></table></div><div class="mut" style="font-size:11px;margin-top:2px">Margin = entry premium × '+lot+' (1 lot) · Return % = net points ÷ entry premium. Buy at the open; the stop then rides up the ladder like the T-ladder — it sits at the highest level the premium has CLOSED above (Short SL → Long SL → Peak → SMP → T1 → T2…), and you exit only when a candle CLOSES below that level (wicks ignored). Profit lock: once the trade is up ~15%, the stop never sits below the midpoint of your entry and the highest price, so you keep at least half the peak gain — small early wiggles do not trigger it. After an exit it waits for a real pullback before re-buying at whichever line the premium bounces from. Automatic or your Peak/Base. '+(SMPFR.on?'After friction.':'Friction off (gross).')+' Hindsight; nothing ordered.</div>'+SMPtradeChart(c,L,trades,'orun:'+keyFull);};
/* T-ladder: buy at T1+15 once the premium CLOSES above T1; the stop rides up the targets — it sits at the highest
   T-level the premium has closed above (T1→T2→T3…), and you exit at that level if it falls back. Re-enters on a fresh breakout. */
window.SMPtLadder=function(D,keyFull){if(!D||!D.c||!D.lv)return '';var L0=D.lv[keyFull];if(!L0||!L0.A)return '';
  var p=keyFull.split('|'),key=p[0],ty=p[1],st=p[2],m=(D.meta||{})[key]||{},lot=SMPLOT[key]||1,td=new Date().toLocaleDateString('en-CA',{timeZone:'Asia/Kolkata'}),AB=SMPeffLv(D,keyFull)||{A:L0.A,B:L0.B,manual:false},L=SMPlvl(AB.A,AB.B);
  var c5=optDedup((D.c5||{})[keyFull]),c=(c5&&c5.t&&c5.t.length>1?c5:optDedup(D.c[keyFull]));if(!c||!c.t||!c.t.length)return '';
  var TL=[['T1',L.T1],['T2',L.T2],['T3',L.T3],['T4',L.T4],['T5',L.T5],['T6',L.T6]].filter(function(x){return x[1]!=null&&isFinite(x[1])});if(!TL.length)return '';
  var BUF=15,n=c.t.length,trades=[],cur=null,S=SMPses(key);
  for(var i=0;i<n;i++){var t=c.t[i],o=c.o[i],h=c.h[i],l=c.l[i],cl=c.c[i];if(h==null||l==null||cl==null)continue;
    if(cur){if(cur.hi==null||h>cur.hi)cur.hi=h;for(var k=TL.length-1;k>=0;k--){if(cl>=TL[k][1]){if(TL[k][1]>cur.stop){cur.stop=TL[k][1];cur.stopName=TL[k][0]}break}}
      var _f50=(cur.entry+cur.hi)/2;if(cur.hi>=cur.entry*1.15&&_f50>cur.stop){cur.stop=_f50;cur.stopName='50% lock'}
      if(cl<SMPsb(cur.stop)){cur.exit=SMPsb(cur.stop);cur.xt=t;cur.why='Closed below '+cur.stopName;trades.push(cur);cur=null}
      else if(t>=(S.mcx?S.c:'14:45')){cur.exit=cl;cur.xt=t;cur.why=(S.mcx?S.lbl:'2:45')+' close';trades.push(cur);cur=null}
      if(cur||(trades.length&&trades[trades.length-1].xt===t))continue}
    if(cur||t<(S.mcx?S.o:'09:15')||t>(S.mcx?S.e:'14:45'))continue;var pc=i>0?c.c[i-1]:null;
    if(cl>=L.T1&&pc!=null&&pc<L.T1&&h>=L.T1+BUF){cur={type:'Enter T1+'+BUF,t:t,entry:Math.round((L.T1+BUF)*100)/100,stop:Math.round(L.T1*100)/100,stopName:'T1'};
      for(var kk=TL.length-1;kk>=0;kk--){if(cl>=TL[kk][1]){if(TL[kk][1]>cur.stop){cur.stop=TL[kk][1];cur.stopName=TL[kk][0]}break}}}}
  if(cur){cur.open=1;cur.now=c.c[n-1];cur.nowt=c.t[n-1];trades.push(cur)}
  var nm=SMPixName(key)+' '+st+' '+ty,fm=function(v){return Number(v).toLocaleString('en-IN',{maximumFractionDigits:2})},tot=0,ttl=nm+' · T-ladder (close above T1 → ride targets) · '+(m.day||td);
  if(!trades.length)return '<div style="font-weight:700;margin:12px 0 2px">'+ttl+'</div><div class="mut" style="font-size:12px">No T1 breakout yet — the premium has not closed above T1 ('+fm(L.T1)+').</div>';
  var rows=trades.map(function(g,i){var px=g.open?g.now:g.exit,pts=px-g.entry,net=pts-SMPfp(g.entry,lot),pnl=net*lot;tot+=pnl;var col=net>=0?'#067a46':'#b03a2e';
    return '<tr style="border-top:1px solid #eee"><td>'+(i+1)+'</td><td>'+g.type+'</td><td>'+g.t+'</td><td style="text-align:right">'+fm(g.entry)+'</td><td>'+(g.open?'open':g.xt)+'</td><td style="text-align:right">'+fm(px)+(g.open?' now'+(g.nowt?' · '+g.nowt:''):'')+'</td><td style="text-align:right;color:'+col+'">'+(pts>=0?'+':'')+fm(pts)+'</td><td style="text-align:right;font-weight:700;color:'+col+'">'+(pnl>=0?'+':'−')+'₹'+Math.round(Math.abs(pnl)).toLocaleString('en-IN')+'</td><td style="text-align:right">₹'+Math.round(g.entry*lot).toLocaleString('en-IN')+'</td><td style="text-align:right;font-weight:700;color:'+col+'">'+(net>=0?'+':'')+(g.entry?(net/g.entry*100).toFixed(1):'0.0')+'%</td><td class="mut" style="font-size:11px">'+(g.open?'riding · stop '+g.stopName+' '+fm(g.stop):g.why)+'</td></tr>'}).join('');
  return '<div style="font-weight:700;margin:12px 0 2px">'+ttl+' ('+trades.length+' trade'+(trades.length>1?'s':'')+')</div><div class="tw"><table data-share-title="'+ttl+'" style="width:100%;border-collapse:collapse;font-size:12px"><tr style="color:#666;text-align:right"><th style="text-align:left">#</th><th style="text-align:left">Type</th><th style="text-align:left">In</th><th>Entry</th><th style="text-align:left">Out</th><th>Exit</th><th>Diff pts</th><th>P&amp;L ₹</th><th>Margin ₹</th><th>Return %</th><th style="text-align:left">Status / stop</th></tr>'+rows+'<tr style="border-top:2px solid #ccc;font-weight:700"><td colspan="7">Total</td><td style="text-align:right;color:'+(tot>=0?'#067a46':'#b03a2e')+'">'+(tot>=0?'+':'−')+'₹'+Math.round(Math.abs(tot)).toLocaleString('en-IN')+'</td><td></td><td></td><td></td></tr></table></div><div class="mut" style="font-size:11px;margin-top:2px">Margin = entry premium × '+lot+' (1 lot) · Return % = net points ÷ entry premium. Rule: when the premium closes above T1, buy at T1+'+BUF+'. The stop rides up the targets — it sits at the highest T-level the premium has closed above (T1, then T2, then T3…); you exit at that level only when a candle CLOSES below it (wicks are ignored). Re-enters on a fresh close above T1. '+(AB.manual?'Your':'Automatic')+' Peak/Base. Hindsight; nothing ordered.</div>';};
/* CPR + opening-range breakout (direction strategy): central pivot P = midpoint of prev-day high (Peak) & low (Base);
   Initial Balance (IB) = the first hour's range. Entry: a candle CLOSES above BOTH the pivot and the IB high (a confirmed
   breakout in the option's own direction — CE catches up-moves, PE catches down-moves). Stop starts at the pivot and trails
   up the targets (highest level the premium has CLOSED above). Exit on a close below the stop; re-enters on a fresh breakout. */
window.SMPcprTrades=function(c,L,mkt,live){
  if(!c||!c.t||!c.t.length||!L||L.A==null||L.B==null)return [];
  var P=(L.A+L.B)/2,I=window.SMPib?SMPib(c,mkt):null,IH=I?I.h:null,IL=I?I.l:null;if(IH==null)return [];
  var ibEnd=mkt==='MCX'?'10:00':'10:15',lastEntry=mkt==='MCX'?'22:45':'14:45',closeT=mkt==='MCX'?'23:30':'14:45';
  var LAD=[['Pivot',P],['IB high',IH],['SMP',L.SMP],['T1',L.T1],['T2',L.T2],['T3',L.T3],['T4',L.T4],['T5',L.T5],['T6',L.T6]].filter(function(x){return x[1]!=null&&isFinite(x[1])}).sort(function(a,b){return a[1]-b[1]});
  // extend the ladder above the top target so a big run keeps ratcheting the stop up (retain profit on a reversal)
  var _hh=c.h.filter(function(v){return v!=null}),_maxH=_hh.length?Math.max.apply(null,_hh):null,_top=LAD.length?LAD[LAD.length-1][1]:P,_step=(L.T6!=null&&L.T5!=null&&L.T6>L.T5)?(L.T6-L.T5):Math.max(0.5,(IH-(IL!=null?IL:_top*0.98))*0.3);
  if(_maxH!=null&&_step>0){for(var _ex=_top+_step,_lab=7;_ex<=_maxH+_step&&_lab<60;_ex+=_step,_lab++)LAD.push(['T'+_lab,Math.round(_ex*100)/100])}
  var trig=Math.max(P,IH),buf=(IL!=null&&IH>IL)?(IH-IL)*0.15:Math.max(0.5,trig*0.0025),trig2=trig+buf,n=c.t.length,trades=[],cur=null,consec=0,MAXL=2;
  for(var i=1;i<n;i++){var t=c.t[i],h=c.h[i],l=c.l[i],cl=c.c[i],pc=c.c[i-1];if(cl==null||h==null||l==null||pc==null)continue;
    if(cur){if(h>cur.hi)cur.hi=h;
      for(var k=LAD.length-1;k>=0;k--){if(cl>=LAD[k][1]){if(LAD[k][1]>cur.stop){cur.stop=LAD[k][1];cur.stopName=LAD[k][0]}break}}
      var _f50=(cur.entry+cur.hi)/2;if(cur.hi>=cur.entry*1.15&&_f50>cur.stop){cur.stop=_f50;cur.stopName='50% lock'}
      if(cl<SMPsb(cur.stop)){cur.exit=SMPsb(cur.stop);cur.xt=t;cur.why='Closed below '+(cur.stopName||'stop');consec=cur.exit<cur.entry?consec+1:0;trades.push(cur);cur=null;continue}
      if(t>=closeT){cur.exit=cl;cur.xt=t;cur.why=(mkt==='MCX'?'11:30':'2:45')+' close';consec=cur.exit<cur.entry?consec+1:0;trades.push(cur);cur=null;continue}
      continue}
    if(t<ibEnd||t>lastEntry||consec>=MAXL)continue;
    if(pc<trig2&&cl>=trig2)cur={type:'LKH breakout',t:t,entry:Math.round(cl*100)/100,hi:h,stop:Math.round(P*100)/100,stopName:'Pivot'};}
  if(cur){if(live){cur.open=1;cur.now=c.c[n-1];cur.nowt=c.t[n-1]}else{cur.exit=c.c[n-1];cur.xt=c.t[n-1];cur.why='day close'}trades.push(cur)}
  return trades};
/* renders the CPR strategy for one strike: trade table + chart with the pivot / IB lines and entry-exit markers */
window.SMPcprOut=function(D,keyFull){if(!D||!D.c||!D.lv)return '';var L0=D.lv[keyFull];if(!L0||!L0.A)return '';
  var p=keyFull.split('|'),key=p[0],ty=p[1],st=p[2],m=(D.meta||{})[key]||{},lot=SMPLOT[key]||1,td=new Date().toLocaleDateString('en-CA',{timeZone:'Asia/Kolkata'}),live=!(m.day&&m.day<td),mkt=(window.MV_FOR==='com'||/^(GOLD|SILVER)/.test(key))?'MCX':'NSE';
  var AB=SMPeffLv(D,keyFull)||{A:L0.A,B:L0.B,manual:false},L=SMPlvl(AB.A,AB.B);
  var c5=optDedup((D.c5||{})[keyFull]),c=(c5&&c5.t&&c5.t.length>1?c5:optDedup(D.c[keyFull]));if(!c||!c.t||!c.t.length)return '';
  var I=window.SMPib?SMPib(c,mkt):null,P=(L.A+L.B)/2,trades=SMPcprTrades(c,L,mkt,live);
  var _ks=Object.keys(D.c).filter(function(k){return k.indexOf(key+'|')===0}).map(function(k){return +k.split('|')[2]}).filter(function(v,i,a){return a.indexOf(v)===i}).sort(function(a,b){return a-b}),_grid=0;for(var _gi=1;_gi<_ks.length;_gi++){var _dd=_ks[_gi]-_ks[_gi-1];if(_dd>0&&(!_grid||_dd<_grid))_grid=_dd}
  var _N=(m.atm&&_grid)?Math.round(Math.abs(m.atm-(+st))/_grid):null,distLabel=_N==null?'':(_N===0?'ATM':'ATM±'+_N);
  var _cc=c.c.filter(function(v){return v!=null}),_ltp=_cc.length?_cc[_cc.length-1]:null,fm=function(v){return Number(v).toLocaleString('en-IN',{maximumFractionDigits:2})};
  var nm=SMPixName(key)+' '+(ty==='CE'?'Call':'Put')+' '+Number(st).toLocaleString('en-IN')+(distLabel?' ('+distLabel+')':'')+(_ltp!=null?' · LTP '+fm(_ltp):''),tot=0,ttl=nm+' · LKH · '+(m.day||td);
  var extra0=[{y:P,n:'Pivot',col:'#111827'}];if(I){extra0.push({y:I.h,n:'IB high',col:'#0369a1'},{y:I.l,n:'IB low',col:'#0369a1',dot:1})}
  if(!trades.length)return '<div style="font-weight:700;margin:12px 0 2px">'+ttl+'</div><div class="mut" style="font-size:12px">No breakout yet — needs a candle to CLOSE above the pivot '+fm(P)+(I?' and the IB high '+fm(I.h):'')+'.</div>'+SMPtradeChart(c,L,[],'lkh:'+keyFull,'',extra0);
  var rows=trades.map(function(g,i){var px=g.open?g.now:g.exit,pts=px-g.entry,net=pts-SMPfp(g.entry,lot),pnl=net*lot;tot+=pnl;var col=net>=0?'#067a46':'#b03a2e';
    return '<tr style="border-top:1px solid #eee"><td>'+(i+1)+'</td><td>'+g.type+'</td><td>'+g.t+'</td><td style="text-align:right">'+fm(g.entry)+'</td><td>'+(g.open?'open':g.xt)+'</td><td style="text-align:right">'+fm(px)+(g.open?' now'+(g.nowt?' · '+g.nowt:''):'')+'</td><td style="text-align:right;color:'+col+'">'+(pts>=0?'+':'')+fm(pts)+'</td><td style="text-align:right;font-weight:700;color:'+col+'">'+(pnl>=0?'+':'−')+'₹'+Math.round(Math.abs(pnl)).toLocaleString('en-IN')+'</td><td style="text-align:right">₹'+Math.round(g.entry*lot).toLocaleString('en-IN')+'</td><td style="text-align:right;font-weight:700;color:'+col+'">'+(net>=0?'+':'')+(g.entry?(net/g.entry*100).toFixed(1):'0.0')+'%</td><td class="mut" style="font-size:11px">'+(g.open?'riding · stop '+(g.stopName||'')+' '+fm(g.stop):g.why)+'</td></tr>'}).join('');
  var extra=[{y:P,n:'Pivot',col:'#111827'}];if(I){extra.push({y:I.h,n:'IB high',col:'#0369a1'},{y:I.l,n:'IB low',col:'#0369a1',dot:1})}
  return '<div style="font-weight:700;margin:12px 0 2px">'+ttl+' ('+trades.length+' trade'+(trades.length>1?'s':'')+')</div><div class="tw"><table data-share-title="'+ttl+'" style="width:100%;border-collapse:collapse;font-size:12px"><tr style="color:#666;text-align:right"><th style="text-align:left">#</th><th style="text-align:left">Type</th><th style="text-align:left">In</th><th>Entry</th><th style="text-align:left">Out</th><th>Exit</th><th>Diff pts</th><th>P&amp;L ₹</th><th>Margin ₹</th><th>Return %</th><th style="text-align:left">Status / stop</th></tr>'+rows+'<tr style="border-top:2px solid #ccc;font-weight:700"><td colspan="7">Total</td><td style="text-align:right;color:'+(tot>=0?'#067a46':'#b03a2e')+'">'+(tot>=0?'+':'−')+'₹'+Math.round(Math.abs(tot)).toLocaleString('en-IN')+'</td><td></td><td></td><td></td></tr></table></div><div class="mut" style="font-size:11px;margin-top:2px">Pivot '+fm(P)+' = midpoint of prev-day Peak '+fm(L.A)+' / Base '+fm(L.B)+(I?' · IB (first hour) '+fm(I.l)+'–'+fm(I.h):'')+'. Entry = a candle CLOSES clear above both the pivot and the IB high (by a buffer, so a marginal poke does not count); stop starts at the pivot and trails up the targets — and keeps ratcheting up past T6 on a big run, so a reversal exits with profit kept, not back at the IB high; exit on a close below. No new entry after 2 stop-outs in a row (anti-whipsaw), and none after 2:45pm (NSE) / 10:45pm (MCX).'+(AB.manual?'Your':'Automatic')+' Peak/Base. Hindsight; nothing ordered.</div>'+SMPtradeChart(c,L,trades,'cpr:'+keyFull,'',extra);};
/* Standalone "Buy at open" panel (its own top tab): Index + Strike + Today/Week/Month, shows the open mock per day. */
window.SMPopenPanel=function(){var el=document.getElementById('openmock');if(!el)return;var D=window.SMPOPT&&SMPOPT.d;
  if(!D||!D.c||!D.meta){el.innerHTML='<h3 style="margin:0 0 8px">If bought at the open</h3><div class="mut">No option data loaded yet.</div>';return}
  var IX=window.SMPOMIX||SMPixKeys()[0]||'NIFTY',PER=window.SMPOMPER||1;
  var strikes=Object.keys(D.c).filter(function(k){return k.indexOf(IX+'|')===0}).sort(function(a,b){var A=a.split('|'),B=b.split('|');return A[1]!==B[1]?(A[1]==='CE'?-1:1):(+A[2]-+B[2])});
  var sel=function(id,cur,list){return '<select id="'+id+'" style="padding:4px 6px;border-radius:8px;border:1px solid var(--bd)">'+list.map(function(o){return '<option value="'+o[0]+'"'+(o[0]===cur?' selected':'')+'>'+o[1]+'</option>'}).join('')+'</select>'};
  var pbtn=function(n,v){return '<button type="button" class="omper" data-p="'+v+'" style="padding:4px 12px;border-radius:8px;border:1px solid '+(PER===v?'#6d28d9':'var(--bd)')+';background:'+(PER===v?'#6d28d9':'#fff')+';color:'+(PER===v?'#fff':'inherit')+';font-weight:600">'+n+'</button>'};
  var hd='<h3 style="margin:0 0 2px">If bought at the open</h3><div class="mut" style="font-size:12px;margin:0 0 8px">Entry at the opening premium → the profit if sold as the premium passes each line (automatic Peak / Base). Hindsight mock, nothing is ordered.</div>';
  if(!strikes.length){el.innerHTML=hd+'<div style="margin:0 0 8px">Index '+sel('omidx',IX,window.SMPINDICES)+'</div><div class="mut">No strikes for this index today.</div>';var i0=document.getElementById('omidx');if(i0)i0.onchange=function(){window.SMPOMIX=i0.value;window.SMPOMSTK=null;SMPopenPanel()};return}
  var STK=window.SMPOMSTK;if(strikes.indexOf(STK)<0)STK=strikes[Math.floor(strikes.length/2)];window.SMPOMSTK=STK;
  var exp=((D.meta||{})[IX]||{}).expiry||'',omday=((D.meta||{})[IX]||{}).day||'',manKey=STK+'|'+exp+'|'+omday,MAN=null;try{var _ab=JSON.parse(localStorage.getItem('smp-ab')||'{}');MAN=_ab[manKey]||_ab[STK+'|'+exp]}catch(e){}
  var abRow='<div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap;margin:0 0 8px;padding:6px 8px;border:1px solid #c7d2fe;border-radius:8px;background:#eef2ff">✏️ Peak <input id="ompk" type="number" step="0.05" value="'+(MAN?MAN.A:'')+'" placeholder="e.g. 417" style="width:90px;padding:4px"> Base <input id="ombs" type="number" step="0.05" value="'+(MAN?MAN.B:'')+'" placeholder="e.g. 257" style="width:90px;padding:4px"><button type="button" id="omabset" style="padding:4px 12px;border-radius:8px;border:1px solid #6d28d9;background:#6d28d9;color:#fff;font-weight:600">Use these</button>'+(MAN&&MAN.A>MAN.B?'<button type="button" id="omabclr" style="padding:4px 10px;border-radius:8px;border:1px solid var(--bd);background:#fff">Use automatic</button> <span style="font-size:11px;color:#6d28d9;font-weight:600">Using your Peak/Base</span>':'<span class="mut" style="font-size:11px">Type AK\'s A / B (e.g. from the 18th) to use them for every line and the mock. Saved for this strike &amp; expiry.</span>')+'</div>';
  el.innerHTML=hd+'<div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap;margin:0 0 8px">Index '+sel('omidx',IX,window.SMPINDICES)+' Strike '+sel('omstk',STK,strikes.map(function(k){var a=k.split('|');return [k,a[2]+' '+a[1]]}))+' '+pbtn('Today',1)+pbtn('Week',7)+pbtn('Month',30)+'</div>'+abRow+'<div id="ombody"><div class="mut">Loading…</div></div>';
  var i=document.getElementById('omidx'),s=document.getElementById('omstk');if(i)i.onchange=function(){window.SMPOMIX=i.value;window.SMPOMSTK=null;SMPopenPanel()};if(s)s.onchange=function(){window.SMPOMSTK=s.value;SMPopenPanel()};
  [].forEach.call(document.querySelectorAll('.omper'),function(b){b.onclick=function(){window.SMPOMPER=+b.dataset.p;SMPopenPanel()}});
  var abSave=function(obj){try{var a=JSON.parse(localStorage.getItem('smp-ab')||'{}');if(obj)a[manKey]=obj;else delete a[manKey];localStorage.setItem('smp-ab',JSON.stringify(a))}catch(e){}};
  var bset=document.getElementById('omabset');if(bset)bset.onclick=function(){var A=parseFloat((document.getElementById('ompk')||{}).value),B=parseFloat((document.getElementById('ombs')||{}).value);if(isFinite(A)&&isFinite(B)&&A>B){abSave({A:A,B:B});SMPopenPanel()}else alert('Enter a Peak and Base where Peak is higher than Base.')};
  var bclr=document.getElementById('omabclr');if(bclr)bclr.onclick=function(){abSave(null);SMPopenPanel()};
  var one=function(dd,key){return (SMPopenMock(dd,key)||'')+(SMPopenRun(dd,key)||'')+(SMPtLadder(dd,key)||'')};
  var draw=function(){var key=window.SMPOMSTK;if(PER===1){document.getElementById('ombody').innerHTML=one(D,key)||'<div class="mut">No data for this strike.</div>';return}
    document.getElementById('ombody').innerHTML='<div class="mut">Loading days…</div>';var days=(window.SMPHDAYS||[]).slice(0,PER);
    Promise.all(days.map(function(d){return SMPhistGet(d)})).then(function(js){var all=[D].concat(js.filter(Boolean)),seen={},out=[];
      all.forEach(function(j){if(!j||!j.meta)return;var dy=(j.meta[IX]||{}).day||'';if(!dy||seen[dy])return;seen[dy]=1;out.push([dy,j])});
      out.sort(function(a,b){return a[0]<b[0]?1:-1});out=out.slice(0,PER);
      var h=out.map(function(x){return one(x[1],key)}).filter(Boolean).join('');
      document.getElementById('ombody').innerHTML=h||'<div class="mut">No data for this strike in that range.</div>'})};
  if(PER>1&&!window.SMPHDAYS){fetch(SMPHIST+'index.json?'+Math.floor(Date.now()/600000)).then(function(r){return r.ok?r.json():{days:{}}}).catch(function(){return {days:{}}}).then(function(ix){window.SMPHDAYS=Object.keys(ix.days||{}).sort().reverse();draw()})}else draw()};
/* Standalone "LKH" panel (its own top tab): Index + distance (ATM / ±3 / ±5), shows direction + LKH breakout trades + chart. */
window.SMPcprPanel=function(){var el=document.getElementById('cprtab');if(!el)return;var D=window.SMPOPT&&SMPOPT.d;
  var hd='<h3 style="margin:0 0 2px">LKH — direction</h3><div class="mut" style="font-size:12px;margin:0 0 8px">Pick a distance from ATM. The app reads which side is breaking out (CPR pivot + first-hour range + price action) and shows the <b>direction of trade</b> — a <b>Call (CE)</b> when the market is rising, a <b>Put (PE)</b> when falling — with the trades and chart. Hindsight mock, nothing is ordered.</div>';
  var sel=function(id,cur,list){return '<select id="'+id+'" style="padding:4px 6px;border-radius:8px;border:1px solid var(--bd)">'+list.map(function(o){return '<option value="'+o[0]+'"'+(String(o[0])===String(cur)?' selected':'')+'>'+o[1]+'</option>'}).join('')+'</select>'};
  var wire=function(){var i=document.getElementById('cpidx'),s=document.getElementById('cpn');if(i)i.onchange=function(){window.SMPCPIX=i.value;SMPcprPanel()};if(s)s.onchange=function(){window.SMPCPN=+s.value;SMPcprPanel()}};
  if(!D||!D.c||!D.meta){el.innerHTML=hd+'<div class="mut">No option data loaded yet.</div>';return}
  var IX=window.SMPCPIX||SMPixKeys()[0]||'NIFTY',N=window.SMPCPN==null?0:window.SMPCPN,m=(D.meta||{})[IX]||{},atm=m.atm;
  var uniq=Object.keys(D.c).filter(function(k){return k.indexOf(IX+'|')===0}).map(function(k){return +k.split('|')[2]}).filter(function(v,i,a){return a.indexOf(v)===i}).sort(function(a,b){return a-b});
  var grid=0;for(var gi=1;gi<uniq.length;gi++){var dd=uniq[gi]-uniq[gi-1];if(dd>0&&(!grid||dd<grid))grid=dd}
  var ctrls='<div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap;margin:0 0 8px">Index '+sel('cpidx',IX,window.SMPINDICES)+' Strike '+sel('cpn',N,[[0,'ATM'],[3,'ATM ± 3'],[5,'ATM ± 5']])+'</div>';
  if(!atm||!grid){el.innerHTML=hd+ctrls+'<div class="mut">No strikes for this index today.</div>';wire();return}
  var ceStk=atm-N*grid,peStk=atm+N*grid,ceK=IX+'|CE|'+ceStk,peK=IX+'|PE|'+peStk;
  var td=new Date().toLocaleDateString('en-CA',{timeZone:'Asia/Kolkata'}),live=!(m.day&&m.day<td),mkt=(window.MV_FOR==='com'||/^(GOLD|SILVER)/.test(IX))?'MCX':'NSE';
  var trOf=function(k){var L0=(D.lv||{})[k];if(!L0||!L0.A)return [];var c5=optDedup((D.c5||{})[k]),c=(c5&&c5.t&&c5.t.length>1?c5:optDedup((D.c||{})[k]));if(!c||!c.t||!c.t.length)return [];return SMPcprTrades(c,SMPlvl(L0.A,L0.B),mkt,live)};
  var ceTr=trOf(ceK),peTr=trOf(peK),fm=function(v){return Number(v).toLocaleString('en-IN',{maximumFractionDigits:2})};
  var last=function(a){return a.length?a[a.length-1].t:''},ceOpen=ceTr.some(function(t){return t.open}),peOpen=peTr.some(function(t){return t.open});
  var dir;if(ceOpen&&!peOpen)dir='UP';else if(peOpen&&!ceOpen)dir='DOWN';else if(ceOpen&&peOpen)dir=last(ceTr)>=last(peTr)?'UP':'DOWN';else if(!ceTr.length&&!peTr.length)dir='FLAT';else dir=last(ceTr)>=last(peTr)?'UP':'DOWN';
  var pts=function(a){var s=0;a.forEach(function(g){s+=((g.open?g.now:g.exit)-g.entry)});return s};
  var sideTxt=function(lbl,stk,ty,a){return lbl+' '+Number(stk).toLocaleString('en-IN')+' '+ty+': '+(a.length?a.length+' trade'+(a.length>1?'s':'')+', '+(pts(a)>=0?'+':'')+fm(pts(a))+' pts':'no breakout')};
  var banner,showK,otherTxt;
  if(dir==='UP'){banner='<div style="padding:9px 13px;border-radius:10px;background:#dcfce7;color:#065f46;font-weight:700;margin:0 0 8px">📈 Direction UP → buy <b>Call (CE) '+Number(ceStk).toLocaleString('en-IN')+'</b>'+(ceOpen?' · riding now':'')+'</div>';showK=ceK;otherTxt=sideTxt('Put side',peStk,'PE',peTr);}
  else if(dir==='DOWN'){banner='<div style="padding:9px 13px;border-radius:10px;background:#fee2e2;color:#991b1b;font-weight:700;margin:0 0 8px">📉 Direction DOWN → buy <b>Put (PE) '+Number(peStk).toLocaleString('en-IN')+'</b>'+(peOpen?' · riding now':'')+'</div>';showK=peK;otherTxt=sideTxt('Call side',ceStk,'CE',ceTr);}
  else{banner='<div style="padding:9px 13px;border-radius:10px;background:#f3f4f6;color:#374151;font-weight:700;margin:0 0 8px">➡️ No breakout either side yet — sideways. Showing whichever side has traded.</div>';showK=ceK;otherTxt=sideTxt('Put side',peStk,'PE',peTr);}
  var hasC=function(k){var c=(D.c||{})[k];return !!(c&&c.t&&c.t.length)};
  if(!hasC(showK)){if(showK===ceK&&hasC(peK))showK=peK;else if(showK===peK&&hasC(ceK))showK=ceK}
  el.innerHTML=hd+ctrls+banner+'<div id="cpbody">'+(SMPcprOut(D,showK)||'<div class="mut">Neither '+Number(ceStk).toLocaleString('en-IN')+' CE nor '+Number(peStk).toLocaleString('en-IN')+' PE has traded yet today at this distance.</div>')+'</div><div class="mut" style="font-size:12px;margin-top:6px">Other side — '+otherTxt+'</div>';
  wire();};
/* "Both sides" tab: pick a Put strike and a Call strike, see each one's open-buy result + the combined day total. */
window.SMPbothPanel=function(){var el=document.getElementById('bothtab');if(!el)return;var D=window.SMPOPT&&SMPOPT.d;
  var hd='<h3 style="margin:0 0 2px">Both sides — Call + Put together</h3><div class="mut" style="font-size:12px;margin:0 0 8px">Pick a Put strike and a Call strike to see both open-buy results together and the combined day total — handy for analysing how both sides played out. Hindsight mock, nothing is ordered.</div>';
  var sel=function(id,cur,list){return '<select id="'+id+'" style="padding:4px 6px;border-radius:8px;border:1px solid var(--bd)">'+list.map(function(o){return '<option value="'+o[0]+'"'+(o[0]===cur?' selected':'')+'>'+o[1]+'</option>'}).join('')+'</select>'};
  var wire=function(){var bi=document.getElementById('bidx'),bp=document.getElementById('bput'),bc=document.getElementById('bcall');if(bi)bi.onchange=function(){window.SMPBIX=bi.value;window.SMPBPUT=null;window.SMPBCALL=null;SMPbothPanel()};if(bp)bp.onchange=function(){window.SMPBPUT=bp.value;SMPbothPanel()};if(bc)bc.onchange=function(){window.SMPBCALL=bc.value;SMPbothPanel()}};
  if(!D||!D.c||!D.meta){el.innerHTML=hd+'<div class="mut">No option data loaded yet.</div>';return}
  var IX=window.SMPBIX||SMPixKeys()[0]||'NIFTY';
  var strikesOf=function(tt){return Object.keys(D.c).filter(function(k){return k.indexOf(IX+'|'+tt+'|')===0}).sort(function(a,b){return (+a.split('|')[2])-(+b.split('|')[2])})};
  var puts=strikesOf('PE'),calls=strikesOf('CE'),lab=function(k){var a=k.split('|');return [k,Number(a[2]).toLocaleString('en-IN')+' '+a[1]]};
  if(!puts.length&&!calls.length){el.innerHTML=hd+'<div>Index '+sel('bidx',IX,window.SMPINDICES)+'</div><div class="mut" style="margin-top:6px">No strikes for this index today.</div>';wire();return}
  var pk=window.SMPBPUT;if(puts.indexOf(pk)<0)pk=puts[Math.floor(puts.length/2)]||null;window.SMPBPUT=pk;
  var ck=window.SMPBCALL;if(calls.indexOf(ck)<0)ck=calls[Math.floor(calls.length/2)]||null;window.SMPBCALL=ck;
  var ctrls='<div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap;margin:0 0 8px">Index '+sel('bidx',IX,window.SMPINDICES)+' Put '+(puts.length?sel('bput',pk,puts.map(lab)):'—')+' Call '+(calls.length?sel('bcall',ck,calls.map(lab)):'—')+'</div>';
  var fm=function(v){return Number(v).toLocaleString('en-IN',{maximumFractionDigits:2})};
  var premLine=function(k){if(!k)return '';var c5=optDedup((D.c5||{})[k]),c=(c5&&c5.t&&c5.t.length>1?c5:optDedup((D.c||{})[k]));if(!c||!c.c)return '';var cc=c.c.filter(function(v){return v!=null}),hh=(c.h||[]).filter(function(v){return v!=null}),ll=(c.l||[]).filter(function(v){return v!=null});if(!cc.length)return '';var lt=cc[cc.length-1],o0=cc[0],chg=o0?(lt/o0-1)*100:0,a=k.split('|');return '<div style="font-size:13px;margin:4px 0 0;padding:7px 11px;border-radius:9px;background:#f8fafc;border:1px solid var(--bd)"><b>'+Number(a[2]).toLocaleString('en-IN')+' '+a[1]+'</b> · LTP <b>'+fm(lt)+'</b> <span style="color:'+(chg>=0?'#067a46':'#b03a2e')+';font-weight:600">'+(chg>=0?'+':'')+chg.toFixed(1)+'%</span> since open · high '+fm(hh.length?Math.max.apply(null,hh):lt)+' · low '+fm(ll.length?Math.min.apply(null,ll):lt)+'</div>'};
  // one merged statement: both sides' open-buy trades in time order
  var rp=pk?SMPopenTrades(D,pk):null,rc=ck?SMPopenTrades(D,ck):null,rd=[];
  if(rp)rp.trades.forEach(function(g){rd.push({g:g,lot:rp.lot,side:rp.ty,strike:rp.st})});
  if(rc)rc.trades.forEach(function(g){rd.push({g:g,lot:rc.lot,side:rc.ty,strike:rc.st})});
  rd.sort(function(a,b){return a.g.t<b.g.t?-1:a.g.t>b.g.t?1:0});
  var tot=0,rows=rd.map(function(d,i){var g=d.g,_fp=g.open?SMPlastPx(D,IX+'|'+d.side+'|'+d.strike):null,px=g.open?(_fp?_fp.px:g.now):g.exit,_nt=g.open?(_fp?_fp.t:g.nowt):null,pts=px-g.entry,net=pts-SMPfp(g.entry,d.lot),pnl=net*d.lot;tot+=pnl;var col=net>=0?'#067a46':'#b03a2e';
    return '<tr style="border-top:1px solid #eee"><td>'+(i+1)+'</td><td style="font-weight:600;color:'+(d.side==='CE'?'#0369a1':'#b45309')+'">'+Number(d.strike).toLocaleString('en-IN')+' '+d.side+'</td><td>'+g.type+'</td><td>'+g.t+'</td><td style="text-align:right">'+fm(g.entry)+'</td><td>'+(g.open?'open':g.xt)+'</td><td style="text-align:right">'+fm(px)+(g.open?' now'+(_nt?' · '+_nt:''):'')+'</td><td style="text-align:right;color:'+col+'">'+(pts>=0?'+':'')+fm(pts)+'</td><td style="text-align:right;font-weight:700;color:'+col+'">'+(pnl>=0?'+':'−')+'₹'+Math.round(Math.abs(pnl)).toLocaleString('en-IN')+'</td><td style="text-align:right">₹'+Math.round(g.entry*d.lot).toLocaleString('en-IN')+'</td><td style="text-align:right;font-weight:700;color:'+col+'">'+(net>=0?'+':'')+(g.entry?(net/g.entry*100).toFixed(1):'0.0')+'%</td><td class="mut" style="font-size:11px">'+(g.open?'riding · stop '+(g.stopName||'')+' '+fm(g.stop):g.why)+'</td></tr>'}).join('');
  var dayStr=(rp&&rp.m.day)||(rc&&rc.m.day)||new Date().toLocaleDateString('en-CA',{timeZone:'Asia/Kolkata'});
  var ttl='Both sides · '+(pk?Number(pk.split('|')[2]).toLocaleString('en-IN')+' PE':'')+(pk&&ck?' + ':'')+(ck?Number(ck.split('|')[2]).toLocaleString('en-IN')+' CE':'')+' · '+dayStr;
  var table=rd.length?'<div class="tw"><table data-share-title="'+ttl+'" style="width:100%;border-collapse:collapse;font-size:12px"><tr style="color:#666;text-align:right"><th style="text-align:left">#</th><th style="text-align:left">Side</th><th style="text-align:left">Type</th><th style="text-align:left">In</th><th>Entry</th><th style="text-align:left">Out</th><th>Exit</th><th>Diff pts</th><th>P&amp;L ₹</th><th>Margin ₹</th><th>Return %</th><th style="text-align:left">Result</th></tr>'+rows+'<tr style="border-top:2px solid #ccc;font-weight:700"><td colspan="8">Combined total</td><td style="text-align:right;color:'+(tot>=0?'#067a46':'#b03a2e')+'">'+(tot>=0?'+':'−')+'₹'+Math.round(Math.abs(tot)).toLocaleString('en-IN')+'</td><td></td><td></td><td></td></tr></table></div>':'<div class="mut" style="margin-top:8px">No trades on either side yet today.</div>';
  var cstr=(tot>=0?'+':'−')+'₹'+Math.abs(Math.round(tot)).toLocaleString('en-IN');
  var SMPB_body='<div style="padding:9px 13px;border-radius:10px;background:'+(tot>=0?'#dcfce7':'#fee2e2')+';color:'+(tot>=0?'#065f46':'#991b1b')+';font-weight:700;margin:0 0 8px">Combined (Put + Call) today: '+cstr+'</div>'+premLine(pk)+premLine(ck)+'<div style="font-weight:700;margin:12px 0 4px">'+ttl+' ('+rd.length+' trade'+(rd.length===1?'':'s')+')</div>'+table+'<div class="mut" style="font-size:11px;margin-top:2px">One combined statement of both strikes\u2019 open-buy trades, in time order. Margin = entry \u00d7 lot · Return % = net \u00f7 entry. Same engine as the open-buy tab (ladder stop + 50% profit lock). Hindsight; nothing ordered.</div>';
  var SKEY='smp-both-save-'+dayStr,selKey=IX+'|'+(pk||'')+'|'+(ck||'');
  try{Object.keys(localStorage).forEach(function(k){if(k.indexOf('smp-both-save-')===0&&k!==SKEY)localStorage.removeItem(k)})}catch(e){}
  var saves={};try{saves=JSON.parse(localStorage.getItem(SKEY)||'{}')||{}}catch(e){}
  var sv=saves[selKey]||null,showSaved=sv&&!window.SMPBLIVE;
  var bb='padding:4px 10px;border-radius:8px;border:1px solid var(--bd);font-size:12px;cursor:pointer';
  var bar=sv?('<div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap;margin:0 0 8px;padding:7px 11px;border-radius:9px;background:'+(showSaved?'#eef2ff':'#f8fafc')+';border:1px solid var(--bd)"><b style="font-size:12px">'+(showSaved?'Saved @ '+sv.at:'Live view')+'</b> <span class="mut" style="font-size:11px">'+(showSaved?'frozen snapshot - reopens the same today':'a saved snapshot from '+sv.at+' exists')+'</span><button type="button" id="btoggle" style="'+bb+';background:#fff">'+(showSaved?'Show live':'Show saved')+'</button><button type="button" id="bsave" style="'+bb+';background:#6d28d9;color:#fff">Update save</button><button type="button" id="bdel" style="'+bb+';background:#fff;color:#b91c1c">Delete</button></div>'):('<div style="margin:0 0 8px"><button type="button" id="bsave" style="padding:5px 12px;border-radius:9px;border:1px solid var(--bd);background:#6d28d9;color:#fff;font-weight:600;font-size:12px;cursor:pointer">Save this view</button> <span class="mut" style="font-size:11px">freeze this statement so it stays the same when you reopen it today</span></div>');
  el.innerHTML=hd+ctrls+bar+(showSaved?sv.body:SMPB_body);
  wire();
  var nowHM=new Date().toLocaleTimeString('en-GB',{hour:'2-digit',minute:'2-digit',timeZone:'Asia/Kolkata'});
  var bs=document.getElementById('bsave');if(bs)bs.onclick=function(){saves[selKey]={at:nowHM,body:SMPB_body};try{localStorage.setItem(SKEY,JSON.stringify(saves))}catch(e){}window.SMPBLIVE=false;SMPbothPanel()};
  var bt=document.getElementById('btoggle');if(bt)bt.onclick=function(){window.SMPBLIVE=!window.SMPBLIVE;SMPbothPanel()};
  var bd=document.getElementById('bdel');if(bd)bd.onclick=function(){delete saves[selKey];try{localStorage.setItem(SKEY,JSON.stringify(saves))}catch(e){}window.SMPBLIVE=false;SMPbothPanel()};
  };

/* Table -> CSV / Excel download (every table that has a Share image button). Cell text keeps its small notes after " · ".
   Numbers such as +12.28, ₹3,307 or −₹878 become real numbers in Excel; the file name comes from the table's title. */
window.SMPtblRows=function(t){var out=[];[].forEach.call(t.rows,function(r){var row=[];[].forEach.call(r.cells,function(c){
    var parts=[];[].forEach.call(c.childNodes,function(n){if(n.nodeType===1&&/^(BUTTON|SELECT|INPUT|SVG|SCRIPT|STYLE)$/i.test(n.tagName))return;var x=(n.textContent||'').replace(/\s+/g,' ').trim();if(x)parts.push(x)});
    var v=parts.join(' · ');row.push(v);for(var k=1;k<(c.colSpan||1);k++)row.push('')});out.push(row)});return out};
window.SMPtblName=function(t){var n=(t.dataset&&t.dataset.shareTitle)||(t.closest('.card')&&(t.closest('.card').querySelector('h1,h2,h3,h4')||{}).textContent)||document.title||'table';
  return n.replace(/[^A-Za-z0-9 ._-]+/g,' ').replace(/\s+/g,' ').trim().slice(0,80)||'table'};
window.SMPtblDownload=function(t,kind,btn){var rows=SMPtblRows(t),name=SMPtblName(t),save=function(blob,ext){var a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download=name+'.'+ext;document.body.appendChild(a);a.click();setTimeout(function(){URL.revokeObjectURL(a.href);a.remove()},1500)};
  if(kind==='csv'){var q=function(v){v=String(v==null?'':v);return /[",\n]/.test(v)?'"'+v.replace(/"/g,'""')+'"':v};save(new Blob(['\ufeff'+rows.map(function(r){return r.map(q).join(',')}).join('\r\n')],{type:'text/csv;charset=utf-8'}),'csv');return}
  var num=function(v){var x=String(v).replace(/\u2212/g,'-').replace(/₹|,|\s/g,'');return /^[+-]?\d+(\.\d+)?$/.test(x)?parseFloat(x):v};
  var go=function(){var X=window.XLSX,ws=X.utils.aoa_to_sheet(rows.map(function(r,i){return i?r.map(num):r})),wb=X.utils.book_new();
    ws['!cols']=rows[0].map(function(_,j){return {wch:Math.min(40,Math.max.apply(null,rows.map(function(r){return String(r[j]||'').length}))+2)}});X.utils.book_append_sheet(wb,ws,'Report');
    save(new Blob([X.write(wb,{bookType:'xlsx',type:'array'})],{type:'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'}),'xlsx');if(btn)btn.textContent='⬇ Excel'};
  if(window.XLSX){go();return}if(btn)btn.textContent='⬇ Excel…';var sc=document.createElement('script');sc.src='https://cdn.jsdelivr.net/npm/xlsx@0.18.5/dist/xlsx.full.min.js';sc.onload=go;
  sc.onerror=function(){if(btn)btn.textContent='⬇ Excel';var q=function(v){v=String(v==null?'':v);return /[",\n]/.test(v)?'"'+v.replace(/"/g,'""')+'"':v};save(new Blob(['\ufeff'+rows.map(function(r){return r.map(q).join(',')}).join('\r\n')],{type:'text/csv;charset=utf-8'}),'csv')};document.head.appendChild(sc)};
window.SMPlvl=function(A,B){var R=A-B,r=function(v){return Math.round(v*100)/100},o={A:A,B:B,LSL:r(A-.236*R),SSL:r(B+.236*R)};
  [['BLU',.146],['SMP',.236],['T1',.876],['T2',1.46],['T3',2.19],['T3A',2.36],['T4',2.774],['T5',3.54],['T6',4.484]].forEach(function(x){o[x[0]]=r(A+x[1]*R)});
  [['BLD',.146],['DSMP',.236],['DT1',.876],['DT2',1.46],['DT3',2.19],['DT3A',2.36],['DT4',2.774],['DT5',3.54],['DT6',4.484]].forEach(function(x){o[x[0]]=r(B-x[1]*R)});return o};
document.addEventListener('change',function(e){var x=e.target;
  if(x.matches&&x.matches('[data-fr]')){SMPFR.on=x.checked;try{localStorage.setItem('smp-frict',JSON.stringify(SMPFR))}catch(er){}SMPredrawAll();return}
  if(!x.matches||!x.matches('select[data-mk]'))return;try{localStorage.setItem('smp-mk',x.value)}catch(er){}
  document.querySelectorAll('[id^=optbox-]').forEach(function(b){var k=b.id.slice(7);try{b.innerHTML=optInner(k)}catch(er){}})});
function alertless(w,t){var s=w.querySelector('.aberr');if(!s){s=document.createElement('b');s.className='aberr';s.style.color='#b03a2e';w.appendChild(s)}s.textContent=t}
window.SMPoptBox=function(key,a){SMPOPT.args[key]=a||{};return '<div class="optbox" id="optbox-'+key+'" style="margin-top:10px;padding:8px 10px;border:1px solid var(--bd);border-radius:10px">'+optInner(key)+'</div>'};
// every 30 seconds: fresh option candles, redrawn in place (the rest of the page keeps its own 1-minute refresh)
setInterval(function(){if(document.hidden)return;SMPoptFetch().then(function(){document.querySelectorAll('.optbox').forEach(function(b){var k=b.id.replace('optbox-','');if(SMPOPT.args[k])b.innerHTML=optInner(k)});
  var ae=document.activeElement;if(ae&&ae.tagName==='SELECT')return;      // don't rebuild while a dropdown is open
  var vis=function(id){var e=document.getElementById(id);return e&&e.offsetParent!==null};  // only the visible live tab, and these keep their selection in window vars
  try{if(vis('bothtab'))SMPbothPanel()}catch(e){}
  try{if(vis('cprtab'))SMPcprPanel()}catch(e){}})},30000);
document.addEventListener('change',function(e){var k=e.target&&e.target.dataset&&e.target.dataset.optk;if(!k||e.target.tagName!=='SELECT')return;e.stopPropagation();var c0=SMPOPT.sel[k]||{},t0=c0.t||'CE',u={k:+e.target.value};u['k'+t0]=+e.target.value;SMPOPT.sel[k]=Object.assign({},c0,u);SMPOPT.saved[k]=Object.assign({},SMPOPT.sel[k]);optSave();var b=document.getElementById('optbox-'+k);if(b)b.innerHTML=optInner(k)},true);
document.addEventListener('click',function(e){var b=e.target.closest&&e.target.closest('button[data-optt]');if(!b)return;var k=b.dataset.optk,c0=SMPOPT.sel[k]||{},t1=b.dataset.optt,u={t:t1};if(c0.k&&!c0['k'+(c0.t||'CE')])u['k'+(c0.t||'CE')]=c0.k;if(c0['k'+t1])u.k=c0['k'+t1];SMPOPT.sel[k]=Object.assign({},c0,u);SMPOPT.saved[k]=Object.assign({},SMPOPT.sel[k]);optSave();var x=document.getElementById('optbox-'+k);if(x)x.innerHTML=optInner(k)});
window.SMPchartRaw=function(c,lv,marks,ud){if(!c||!c.t||!c.t.length)return'';
  var fm=function(v){var d=Math.abs(v)>=1000?0:Math.abs(v)>=100?1:2;return Number(v).toLocaleString('en-IN',{maximumFractionDigits:d,minimumFractionDigits:d})};
  var nar=(window.innerWidth||800)<600,LV=lv.filter(function(l){return l.y!=null&&isFinite(l.y)}),NL=LV.length,FS=(nar?13:12)-(NL>12?2:0),GAP=(nar?17:15)-(NL>12?3:0),wide=(window.innerWidth||800)>=1100,W=nar?400:wide?980:640,Hh=Math.max(window.SMPCOMPACT?(nar?330:wide?340:250):(nar?460:wide?430:330),NL*GAP+44),ML=4,MR=(nar?146:136)+(LV.some(function(l){return l.sfx})?(nar?52:46):0),MT=10,MB=22,n=c.t.length;   // phones: a taller, narrower drawing so the labels stay readable
  var HH=c.h.filter(function(v){return v!=null}),LL=c.l.filter(function(v){return v!=null});if(!HH.length)return'';var cmx=Math.max.apply(null,HH),cmn=Math.min.apply(null,LL),cr=(cmx-cmn)||1,near=LV.filter(function(l){return l.y<=cmx+cr*0.6&&l.y>=cmn-cr*0.6}).map(function(l){return l.y});
  var mx=Math.max.apply(null,[cmx].concat(near)),mn=Math.min.apply(null,[cmn].concat(near)),pad=(mx-mn)*0.04||1,hi=mx+pad,lo=mn-pad,pw=(W-ML-MR)/n;
  var Y=function(v){return MT+(hi-Math.min(hi,Math.max(lo,v)))/(hi-lo)*(Hh-MT-MB)},s='<svg class="smpc" data-g="'+[ML,MR,MT,MB,W,Hh,hi,lo,n].join(',')+'" data-t="'+c.t.join(',')+'" data-ohlc="'+c.t.map(function(t,i){return [c.o[i],c.h[i],c.l[i],c.c[i]].map(function(v){return v==null?'':+(+v).toFixed(2)}).join(' ')}).join(',')+'" viewBox="0 0 '+W+' '+Hh+'" style="width:100%;height:auto;touch-action:pan-y">';
  [0.25,0.5,0.75].forEach(function(q){var v=hi-(hi-lo)*q;s+='<line x1="'+ML+'" x2="'+(W-MR)+'" y1="'+Y(v)+'" y2="'+Y(v)+'" stroke="#8882" stroke-width="0.5"/>'});
  var step=Math.max(1,Math.round(n/(nar?4:6)));c.t.forEach(function(t,i){var x=ML+i*pw+pw/2;if(i%step===0&&i>0&&i<n-step/2)s+='<line x1="'+x+'" x2="'+x+'" y1="'+MT+'" y2="'+(Hh-MB)+'" stroke="#8882" stroke-width="0.5"/><text x="'+x+'" y="'+(Hh-6)+'" font-size="11" text-anchor="middle" fill="#888">'+t+'</text>'});
  c.t.forEach(function(t,i){if(c.c[i]==null||c.o[i]==null||c.h[i]==null||c.l[i]==null)return;var x=ML+i*pw+pw/2,cl=c.c[i]>=c.o[i]?'cu':'cd';
    s+='<line x1="'+x+'" x2="'+x+'" y1="'+Y(c.h[i])+'" y2="'+Y(c.l[i])+'" class="'+cl+'"/><rect x="'+(x-pw*0.35)+'" width="'+(pw*0.7)+'" y="'+Y(Math.max(c.o[i],c.c[i]))+'" height="'+Math.max(1,Math.abs(Y(c.o[i])-Y(c.c[i])))+'" class="'+cl+'"/>'});
  var L=LV.map(function(l){return {n:l.n,sfx:l.sfx,y:l.y,col:l.col,dot:l.dot,out:l.y>hi?'↑ ':l.y<lo?'↓ ':'',py:Y(l.y)}}).sort(function(a,b){return a.py-b.py});
  SMPspread(L,MT+6,Hh-MB-2,GAP);
  L.forEach(function(l){s+=(l.out?'':'<line x1="'+ML+'" x2="'+(W-MR)+'" y1="'+l.py+'" y2="'+l.py+'" class="ln" stroke="'+l.col+'"'+(l.dot?' style="stroke-dasharray:1.5 2.5;stroke-width:1.6"':'')+'/>')+'<text x="'+(W-MR+4)+'" y="'+(l.ly+4)+'" font-size="'+FS+'" fill="'+l.col+'">'+l.out+l.n+' '+fm(l.y)+(l.sfx||'')+'</text>'});
  // lines the user drew: purple, dotted; horizontal at a price, vertical at a candle time
  if(ud){(ud.h||[]).forEach(function(hv){var v=typeof hv==='object'?hv.v:hv,ht=typeof hv==='object'&&hv.t?' · '+hv.t:'';if(v<lo||v>hi)return;var y=Y(v);s+='<line x1="'+ML+'" x2="'+(W-MR)+'" y1="'+y+'" y2="'+y+'" stroke="#7c3aed" stroke-width="1.6" stroke-dasharray="2 3"/><text x="'+(ML+4)+'" y="'+(y-4)+'" font-size="'+FS+'" font-weight="700" fill="#7c3aed" stroke="#fff" stroke-width="3" paint-order="stroke">✎ '+fm(v)+ht+'</text>'});
    (ud.v||[]).forEach(function(tm){var i=c.t.indexOf(tm);if(i<0)return;var x=ML+i*pw+pw/2;s+='<line x1="'+x+'" x2="'+x+'" y1="'+MT+'" y2="'+(Hh-MB)+'" stroke="#7c3aed" stroke-width="1.6" stroke-dasharray="2 3"/><text x="'+(x+3)+'" y="'+(MT+FS)+'" font-size="'+FS+'" font-weight="700" fill="#7c3aed" stroke="#fff" stroke-width="3" paint-order="stroke">✎ '+tm+'</text><rect x="'+(x-FS*1.7)+'" y="'+(Hh-MB+2)+'" width="'+(FS*3.4)+'" height="'+(FS*1.35)+'" rx="3" fill="#7c3aed"/><text x="'+x+'" y="'+(Hh-MB+2+FS*1.02)+'" font-size="'+(FS-1)+'" text-anchor="middle" fill="#fff" font-weight="700">'+tm+'</text>'})}
  // stop-loss paths (k:'path'): a red step line that follows a trade's stop as it trails up, from entry to exit
  (marks||[]).forEach(function(m){if(m.k!=='path'||!m.pts||m.pts.length<1)return;var d='',lx=null,ly=null,cl=function(v){return Math.max(MT,Math.min(Hh-MB,v))};
    m.pts.forEach(function(p,j){var i=SMPmarkIdx(c.t,p[0]);if(i<0)return;var x=ML+i*pw+pw/2,y=cl(Y(p[1]));d+=(d?' H'+x.toFixed(1)+' V'+y.toFixed(1):'M'+x.toFixed(1)+' '+y.toFixed(1));lx=x;ly=y});
    if(d){var ie=SMPmarkIdx(c.t,m.end);var xe=ie<0?lx:ML+ie*pw+pw/2;d+=' H'+xe.toFixed(1);s+='<path d="'+d+'" fill="none" stroke="#dc2626" stroke-width="2"/>';
      if(m.l)s+='<text x="'+(xe+3)+'" y="'+(ly+FS*0.35)+'" font-size="'+(FS-1)+'" font-weight="700" fill="#dc2626" stroke="#fff" stroke-width="3" paint-order="stroke">'+m.l+'</text>'}});
  marks=(marks||[]).filter(function(m){return m.k!=='path'});
  // trade symbols: yellow ▲ buy / call, red ▼ sell / put, purple ◆ exit, each with its words beside it
  var mi=[];(marks||[]).forEach(function(m){var i=SMPmarkIdx(c.t,m.t);if(i<0)return;var x=ML+i*pw+pw/2;mi.push({x:x,y:m.k==='buy'?Y(c.l[i]):m.k==='sell'?Y(c.h[i]):Y(c.c[i]),k:m.k,l:m.l||''})});
  s+=SMPmarkSvg(mi,FS,2,W-MR-2,MT,Hh-MB);
  return s+'<text x="'+ML+'" y="'+(Hh-6)+'" font-size="11" fill="#888">'+c.t[0]+'</text><text x="'+(W-MR)+'" y="'+(Hh-6)+'" font-size="11" text-anchor="end" fill="#888">'+c.t[n-1]+'</text></svg>'};
/* + / − zoom on every chart (PC and phone).
   Candle charts: + shows fewer candles, bigger; − shows more; ◀ ▶ move back and forward in time; Reset shows the whole day.
   The zoom is remembered for each chart, so the 1-minute auto refresh keeps it; when you are at the newest candle, new candles keep coming in. */
window.SMPZ={};window.SMPZS={};window.SMPZN=0;window.SMPDRAW={};
window.SMPud=function(k){if(!/^z\d/.test(k)){try{var a=JSON.parse(localStorage.getItem('smp-draw')||'{}');if(a[k])return a[k]}catch(e){}}return (SMPDRAW[k]||{}).ud||{h:[],v:[]}};
function udSave(k,ud){SMPDRAW[k]=Object.assign(SMPDRAW[k]||{},{ud:ud});if(/^z\d/.test(k))return;try{var a=JSON.parse(localStorage.getItem('smp-draw')||'{}');if(ud.h.length||ud.v.length)a[k]=ud;else delete a[k];localStorage.setItem('smp-draw',JSON.stringify(a))}catch(e){}}
function zbar(k){var dm=(SMPDRAW[k]||{}).m;return (dm?'<div class="zbar dbar"><span class="dhint">'+(dm==='h'?'Tap the chart where you want the horizontal line':dm==='v'?'Tap the candle where you want the vertical line':'Tap a line button')+'</span><button type="button" data-dw="h" class="'+(dm==='h'?'on':'')+'">— Horizontal</button><button type="button" data-dw="v" class="'+(dm==='v'?'on':'')+'">│ Vertical</button><button type="button" data-dw="clr">Clear lines</button><button type="button" data-dw="done">Done</button></div>':'')+'<div class="zbar"><button type="button" data-dw="go" title="Draw lines">✏️ Draw</button><button type="button" data-zz="in" title="Zoom in">+</button><button type="button" data-zz="out" title="Zoom out">−</button><button type="button" data-zz="l" title="Earlier">◀</button><button type="button" data-zz="r" title="Later">▶</button><button type="button" data-zz="0">Reset</button></div>'}
function zdraw(k){var A=SMPZ[k],c=A.c,N=c.t.length,st=SMPZS[k];if(!st||st.n>=N)return SMPchartRaw(c,A.lv,A.marks,SMPud(k));
  var LE=N;while(LE>1&&c.c&&c.c[LE-1]==null)LE--;   // zoomed in at the live end: end at the newest candle, not at the empty rest of the day
  var n=Math.max(8,st.n),e=st.live?LE:Math.min(N,Math.max(n,st.e)),b=Math.max(0,e-n),cs={};
  Object.keys(c).forEach(function(x){cs[x]=Array.isArray(c[x])&&c[x].length===N?c[x].slice(b,e):c[x]});
  var mk=(A.marks||[]).filter(function(m){var i=SMPmarkIdx(c.t,m.t);return i>=b&&i<e});
  return SMPchartRaw(cs,A.lv,mk,SMPud(k))}
window.SMPchart=function(c,lv,marks,key){if(!c||!c.t||!c.t.length)return'';if(window.SMPSESS)c=SMPpad(c,SMPSESS[0],SMPSESS[1]);key=key||('z'+(SMPZN++));SMPZ[key]={c:c,lv:lv,marks:marks};
  return '<div class="zc" data-zk="'+key+'">'+zbar(key)+'<div class="zcs">'+zdraw(key)+'</div></div>'};
/* other charts (Fibonacci trade chart, portfolio line): + / − make the picture bigger or smaller; slide sideways to see the rest */
window.SMPmag=function(svg,key){var z=(SMPZS['m:'+key]||{}).z||1;return '<div class="zm" data-zm="'+key+'"><div class="zbar"><button type="button" data-zz="in">+</button><button type="button" data-zz="out">−</button><button type="button" data-zz="0">Reset</button></div><div class="zms"><div class="zmi" style="width:'+(z*100)+'%">'+svg+'</div></div></div>'};
document.addEventListener('click',function(e){var b=e.target.closest&&e.target.closest('button[data-zz]');if(!b)return;var a=b.dataset.zz,w=b.closest('.zc');
  if(w){var k=w.dataset.zk,A=SMPZ[k];if(!A)return;var N=A.c.t.length,st=SMPZS[k]||{n:N,e:N,live:true};
    if(a==='in')st.n=Math.max(8,Math.round(st.n*0.6));else if(a==='out')st.n=Math.min(N,Math.round(st.n*1.6));
    else if(a==='l'){st.e=Math.max(st.n,(st.live?N:st.e)-Math.max(1,Math.round(st.n/3)));st.live=false}
    else if(a==='r'){st.e=(st.live?N:st.e)+Math.max(1,Math.round(st.n/3));if(st.e>=N){st.e=N;st.live=true}}
    else st={n:N,e:N,live:true};
    if(st.live)st.e=N;SMPZS[k]=st;w.querySelector('.zcs').innerHTML=zdraw(k);return}
  var m=b.closest('.zm');if(!m)return;var key='m:'+m.dataset.zm,z=(SMPZS[key]||{}).z||1;
  z=a==='in'?Math.min(4,z*1.5):a==='out'?Math.max(1,z/1.5):1;SMPZS[key]={z:z};var inr=m.querySelector('.zmi'),sc=m.querySelector('.zms'),f=sc.scrollLeft/(sc.scrollWidth||1);
  inr.style.width=(z*100)+'%';sc.scrollLeft=f*sc.scrollWidth});
window.SMPdeliver=function(png,name,title){
  // the picture is shared and saved as JPEG (WhatsApp's usual photo format); the clipboard copy stays PNG (the only picture type browsers allow there)
  var mob=/Android|iPhone|iPad|iPod|Mobile/i.test(navigator.userAgent),jname=String(name).replace(/\.png$/i,'')+'.jpg';
  function toast(t){var d=document.createElement('div');d.textContent=t;d.style.cssText='position:fixed;left:50%;bottom:24px;transform:translateX(-50%);background:#111;color:#fff;padding:10px 16px;border-radius:10px;font:14px system-ui,sans-serif;z-index:99999;max-width:90%;box-shadow:0 4px 16px #0005';document.body.appendChild(d);setTimeout(function(){d.remove()},4500)}
  function jpeg(cb){try{var u=URL.createObjectURL(png),im=new Image();im.onload=function(){var W0=im.naturalWidth,H0=im.naturalHeight,k=Math.min(1,8000/Math.max(W0,H0),Math.sqrt(4e7/(W0*H0))),c=document.createElement('canvas');c.width=Math.round(W0*k);c.height=Math.round(H0*k);var x=c.getContext('2d');x.fillStyle='#fff';x.fillRect(0,0,c.width,c.height);x.imageSmoothingQuality='high';x.drawImage(im,0,0,c.width,c.height);URL.revokeObjectURL(u);c.toBlob(function(j){cb(j||png,j?jname:name)},'image/jpeg',0.97)};im.onerror=function(){cb(png,name)};im.src=u}catch(e){cb(png,name)}}
  function save(bl,nm){var a=document.createElement('a');a.href=URL.createObjectURL(bl);a.download=nm;document.body.appendChild(a);a.click();setTimeout(function(){a.remove();URL.revokeObjectURL(a.href)},2000)}
  if(mob){jpeg(function(bl,nm){var f=null;try{f=new File([bl],nm,{type:bl.type||'image/jpeg'})}catch(e){}
    if(f&&navigator.canShare&&navigator.canShare({files:[f]}))navigator.share({files:[f]}).catch(function(e){if(e&&e.name!=='AbortError'){save(bl,nm);toast('Sharing failed, so the picture was saved. Attach it in WhatsApp from your photos/downloads.')}});
    else{save(bl,nm);toast('Picture saved. Attach it in WhatsApp from your photos/downloads.')}});return}
  // PC: open the Windows / Mac share window first (WhatsApp, Telegram... receive it as a picture); if the PC has none, copy + save as before
  if(navigator.canShare){jpeg(function(bl,nm){var f=null;try{f=new File([bl],nm,{type:'image/jpeg'})}catch(e){}
    if(f&&navigator.canShare({files:[f]})){navigator.share({files:[f],title:title||'SMP SCANNERS'}).catch(function(e){if(e&&e.name!=='AbortError')pcFallback()})}else pcFallback()});return}
  pcFallback();
  function pcFallback(){
  var copied=null;
  if(navigator.clipboard&&window.ClipboardItem){try{copied=navigator.clipboard.write([new ClipboardItem({'image/png':png})]).then(function(){return true},function(){return false})}catch(e){copied=null}}
  jpeg(function(bl,nm){save(bl,nm);
    if(copied)copied.then(function(ok){toast(ok?'Picture copied. Open WhatsApp and press Ctrl+V. (Also saved to Downloads as JPEG.)':'Picture saved to Downloads (JPEG). Attach it in WhatsApp with the paperclip.')});
    else toast('Picture saved to Downloads (JPEG). Attach it in WhatsApp with the paperclip.')})
  }
};
(function(){
  var f=(location.pathname.split('/').pop()||'index.html').toLowerCase(),
      P=[['index.html','Stocks','<svg viewBox="0 0 24 24"><path d="M3 17l5-5 4 4 8-9"/><path d="M15 7h5v5"/></svg>'],
         ['options.html','Options','<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="8"/><path d="M12 7v5l3 2"/></svg>'],
         ['commodities.html','Commodities','<svg viewBox="0 0 24 24"><path d="M12 3l7 4v6c0 4-3 6-7 8-4-2-7-4-7-8V7z"/></svg>'],
         ['mcxoptions.html','MCX options','<svg viewBox="0 0 24 24"><circle cx="9" cy="12" r="5"/><circle cx="15" cy="12" r="5"/></svg>','MCX opt'],
         ['portfolio.html','Portfolio','<svg viewBox="0 0 24 24"><path d="M4 8h16v11H4z"/><path d="M9 8V5h6v3"/><path d="M4 13h16"/></svg>'],
         ['guide.html','Guide','<svg viewBox="0 0 24 24"><path d="M5 4h10a4 4 0 014 4v12H9a4 4 0 01-4-4z"/><path d="M9 8h6M9 12h6"/></svg>']];
  if(f===''||f==='/')f='index.html';
  var fp=f;
  var sub={'index.html':'Stock scanner','options.html':'Option helper','commodities.html':'Commodity helper','mcxoptions.html':'Commodity options','portfolio.html':'Portfolio','guide.html':'Guide'}[f]||'';
  // app version, read from the ?v= number on smp.js (YYYYMMDDHHMM), shown under the title so you can see when the app was last updated
  var SMPVER=(function(){var sc=document.querySelector('script[src*="smp.js"]'),m=sc&&sc.src.match(/[?&]v=(\d{4})(\d\d)(\d\d)(\d\d)?(\d\d)?/);if(!m)return'';
    var M=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'][+m[2]-1],t='';if(m[4]){var h=+m[4],ap=h>=12?'pm':'am';h=h%12||12;t=', '+h+':'+(m[5]||'00')+' '+ap}
    return 'Version '+(+m[3])+' '+M+' '+m[1]+t})();
  function go(){
    if(document.querySelector('.smp-bar'))return;
    var bar=document.createElement('header');bar.className='smp-bar';
    bar.innerHTML='<img src="icon-192.png?v=a2" alt=""><div class="t"><b>SMP SCANNERS</b><span>'+sub+'</span>'+(SMPVER?'<small class="smp-ver">'+SMPVER+'</small>':'')+'</div><nav class="smp-top">'+
      P.map(function(p){return '<a href="'+p[0]+'"'+(p[0]===fp?' class="on"':'')+'>'+p[1]+'</a>'}).join('')+'</nav>'+(fp==='portfolio.html'?'':'<a class="smp-pf" href="portfolio.html">Portfolio</a>')+'<button type="button" class="smp-rf" title="Reload the whole page now (it also refreshes by itself every minute)">⟳ Refresh</button>';
    if(!document.getElementById('smp-pf-css')){var st=document.createElement('style');st.id='smp-pf-css';st.textContent='.smp-rf{flex:0 0 auto;width:auto;color:#fff;font-weight:700;font-size:13px;padding:7px 12px;border-radius:999px;background:rgba(255,255,255,.2);border:0;cursor:pointer;white-space:nowrap;margin-left:6px}.smp-rf:active{background:rgba(255,255,255,.35)}.smp-pf{color:#fff;text-decoration:none;font-weight:700;font-size:13px;padding:7px 12px;border-radius:999px;background:rgba(255,255,255,.2);white-space:nowrap}@media (min-width:820px){.smp-pf{display:none}}';document.head.appendChild(st)}
    document.body.insertBefore(bar,document.body.firstChild);
    // "Install app" strip under the top bar (not shown inside the installed app, or for 7 days after ✕)
    (function(){var inApp=(window.matchMedia&&matchMedia('(display-mode: standalone)').matches)||navigator.standalone;var hid=0;try{hid=+localStorage.getItem('smp-inst-hide')||0}catch(e){}
      if(inApp||Date.now()-hid<7*864e5)return;
      var d=document.createElement('div');d.className='smp-inst';d.innerHTML='<span>📲 Install <b>SMP SCANNERS</b> as an app on this device</span><button type="button" class="ib">Install app</button><button type="button" class="ix" title="Hide for 7 days">✕</button>';
      var st=document.createElement('style');st.textContent='.smp-inst{display:flex;align-items:center;gap:8px;flex-wrap:nowrap;margin:8px 12px 0;padding:8px 12px;border-radius:12px;background:#e8f0fe;border:1px solid #bcd0f7;font-size:13px}.smp-inst span{flex:1 1 200px}.smp-inst .ib{background:#1e4fd6;color:#fff;border:0;border-radius:999px;padding:6px 14px;font-weight:700;cursor:pointer;width:auto}.smp-inst .ix{background:none;border:0;font-size:16px;cursor:pointer;color:#5e6b82;width:auto;padding:4px 6px}.smp-inst .help{flex-basis:100%;color:#13203b}';document.head.appendChild(st);
      bar.parentNode.insertBefore(d,bar.nextSibling);
      d.querySelector('.ix').onclick=function(){try{localStorage.setItem('smp-inst-hide',Date.now())}catch(e){}d.remove()};
      d.querySelector('.ib').onclick=function(){var ev=window.SMPinstEv;
        if(ev){ev.prompt();(ev.userChoice||Promise.resolve()).then(function(r){if(r&&r.outcome==='accepted')d.remove()});window.SMPinstEv=null;return}
        var ios=/iphone|ipad|ipod/i.test(navigator.userAgent),h=d.querySelector('.help')||d.appendChild(document.createElement('div'));h.className='help';
        h.innerHTML=ios?'On iPhone / iPad (Safari): tap the <b>Share</b> button ⬆ at the bottom, then <b>Add to Home Screen</b>.':'In Chrome: tap the <b>⋮ menu</b> (top right) → <b>Install app</b> or <b>Add to Home screen</b> → <b>Install</b>. On a PC: click the install icon ⊕ at the right end of the address bar.'};
      window.addEventListener('appinstalled',function(){d.remove()})})();
    var rf=bar.querySelector('.smp-rf');if(rf)rf.onclick=function(){rf.textContent='⟳ …';   // fetch the newest app files first (phones keep copies for a while), then reload
      var u=[location.href,'smp.js','smp.css','morning.js'],sw=navigator.serviceWorker;
      Promise.all(u.map(function(x){return fetch(x,{cache:'reload'}).catch(function(){})})).then(function(){return sw&&sw.getRegistration?sw.getRegistration().then(function(r){return r&&r.update()}):null}).catch(function(){}).then(function(){location.reload()})};
    // phones pause a page in the background: when you come back after 30 s or more, fetch the latest data straight away
    var hidAt=0;document.addEventListener('visibilitychange',function(){if(document.hidden){hidAt=Date.now();return}if(hidAt&&Date.now()-hidAt>30000&&typeof window.load==='function'){try{window.load()}catch(e){}}});
    var bot=document.createElement('nav');bot.className='smp-bot';
    bot.innerHTML=P.map(function(p){return '<a href="'+p[0]+'"'+(p[0]===fp?' class="on"':'')+'>'+p[2]+(p[3]||p[1])+'</a>'}).join('');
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
    // a horizontally scrolled table moves its sticky first column over the others: measure with the scroll at the start
    var sc=[],pe=t.parentElement;while(pe&&pe!==document.body){if(pe.scrollLeft){sc.push([pe,pe.scrollLeft]);pe.scrollLeft=0}pe=pe.parentElement}
    try{return draw0(t)}finally{sc.forEach(function(a){a[0].scrollLeft=a[1]})}}
  function draw0(t){
    var tr=t.getBoundingClientRect(),cells=[].slice.call(t.querySelectorAll('th,td')),hid=[];
    cells.forEach(function(c){var tx=c.textContent.trim().toLowerCase();if(c.tagName==='TH'&&(tx==='chart'||tx==='')){var r=c.getBoundingClientRect();if(r.width>0&&c.colSpan===1)hid.push({x0:r.left-tr.left,w:r.width})}});
    function sx(x){var d=0;hid.forEach(function(h){d+=Math.max(0,Math.min(x-h.x0,h.w))});return x-d}
    function hidden(x){return hid.some(function(h){return x>h.x0&&x<h.x0+h.w})}
    var xl=null;try{if(t.dataset&&t.dataset.shareLines&&window[t.dataset.shareLines])xl=window[t.dataset.shareLines]()}catch(e){xl=null}
    xl=xl||[];var XH=xl.length?xl.length*24+14:0;
    var W=Math.ceil(sx(tr.width)),PAD=14,HEAD=50,FOOT=26,H=Math.ceil(tr.height);
    var sc=Math.min(4,16000/(H+HEAD+FOOT+XH),16000/(W+PAD*2));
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
          SMPdeliver(bl,name,'SMP SCANNERS');
        },'image/png');
      }catch(e){btn.textContent=o;alert('Image failed: '+e.message)}
    },30);
  }
  function svgShare(sv,btn){
    var o=btn.textContent;btn.textContent='Making…';
    setTimeout(function(){
      try{
        var vb=(sv.getAttribute('viewBox')||'0 0 640 200').split(/[\s,]+/).map(Number),W=vb[2],H=vb[3],K=3,props=['stroke','stroke-width','stroke-dasharray','fill','fill-opacity','opacity','font-size','font-family','font-weight','text-anchor'];
        var cl=sv.cloneNode(true),a=[sv].concat([].slice.call(sv.querySelectorAll('*'))),b=[cl].concat([].slice.call(cl.querySelectorAll('*')));
        a.forEach(function(e,i){var cs=getComputedStyle(e),st='';props.forEach(function(q){var v=cs.getPropertyValue(q);if(v)st+=q+':'+v+';'});b[i].setAttribute('style',(b[i].getAttribute('style')||'')+';'+st)});
        cl.setAttribute('xmlns','http://www.w3.org/2000/svg');cl.setAttribute('width',W);cl.setAttribute('height',H);
        var bg=getComputedStyle(document.body).backgroundColor;if(!bg||/rgba\(0, 0, 0, 0\)|transparent/.test(bg))bg='#ffffff';
        var fg=getComputedStyle(document.body).color||'#111',card=sv.closest('.card,section,div');
        var ob=sv.closest('.optbox'),tt0=ob&&ob.querySelector('[data-sharettl]'),
            info=ob?[].slice.call(ob.querySelectorAll('[data-sharetxt]')).map(function(e){return (e.tagName==='SPAN'?(e.textContent||'').replace(/\s+/g,' ').replace('🕒',' · 🕒').replace(/·\s*·/g,'·'):(e.innerText||e.textContent||'')).replace(/[ \t]+/g,' ').trim()}).join('\n').split('\n').map(function(t){return t.trim()}).filter(Boolean):[];
        var ttl=(tt0&&tt0.textContent.trim())||sv.getAttribute('data-share-title')||(card&&card.querySelector('h1,h2,h3,b')?card.querySelector('h1,h2,h3,b').textContent.trim():'Chart'),
            when=new Date().toLocaleString('en-IN',{dateStyle:'medium',timeStyle:'short'});
        var img=new Image(),url=URL.createObjectURL(new Blob([new XMLSerializer().serializeToString(cl)],{type:'image/svg+xml;charset=utf-8'}));
        img.onload=function(){
          var mc=document.createElement('canvas').getContext('2d');mc.font='13px system-ui,sans-serif';var IL=[];
          info.forEach(function(t){var ws=t.split(' '),ln='';ws.forEach(function(w){var tr=ln?ln+' '+w:w;if(mc.measureText(tr).width>W-4&&ln){IL.push(ln);ln=w}else ln=tr});if(ln)IL.push(ln)});
          var P=14,HD=46+IL.length*18+(IL.length?6:0),FT=26,cv=document.createElement('canvas');cv.width=(W+P*2)*K;cv.height=(H+HD+FT)*K;
          var x=cv.getContext('2d');x.scale(K,K);x.fillStyle=bg;x.fillRect(0,0,cv.width,cv.height);
          x.fillStyle=fg;x.font='700 16px system-ui,sans-serif';x.textBaseline='middle';x.fillText(ttl.slice(0,70),P,19);
          x.font='11px system-ui,sans-serif';x.globalAlpha=.6;x.fillText(when,P,38);x.globalAlpha=1;
          x.font='13px system-ui,sans-serif';IL.forEach(function(t,i){x.fillStyle=/Strong/.test(t)&&/strength/i.test(t)?'#0a7a3d':/Weak/.test(t)&&/strength/i.test(t)?'#b03a2e':fg;x.fillText(t,P,56+i*18)});x.fillStyle=fg;
          x.drawImage(img,P,HD,W,H);URL.revokeObjectURL(url);
          x.globalAlpha=.6;x.font='11px system-ui,sans-serif';x.fillText('SMP SCANNERS',P,HD+H+14);x.globalAlpha=1;
          cv.toBlob(function(bl){
            btn.textContent=o;if(!bl){alert('Could not make the image');return}
            var name='smp-chart-'+new Date().toISOString().slice(0,16).replace(/[-:T]/g,'')+'.png',f;
            SMPdeliver(bl,name,'SMP SCANNERS');
          },'image/png');
        };
        img.onerror=function(){btn.textContent=o;alert('Could not make the chart image')};
        img.src=url;
      }catch(e){btn.textContent=o;alert('Image failed: '+e.message)}
    },30);
  }
  var tm=0;
  function scan(){
    css();
    [].forEach.call(document.querySelectorAll('table'),function(t){
      if(t.closest('.smp-img')||t.getAttribute('data-noshareimg'))return;
      var w=t.closest('.tw')||t,p=w.previousElementSibling,vis=t.offsetParent!==null&&t.rows.length>1;
      var has=p&&p.classList&&p.classList.contains('smp-img');
      if(vis&&!has){var d=document.createElement('div');d.className='smp-img';var b=document.createElement('button');b.type='button';b.textContent='📷 Share image';b.onclick=function(){share(t,b)};d.appendChild(b);
        if(!t.closest('[data-nodl]')){var bc=document.createElement('button');bc.type='button';bc.textContent='⬇ CSV';bc.style.marginLeft='6px';bc.onclick=function(){SMPtblDownload(t,'csv')};d.appendChild(bc);
          var bx=document.createElement('button');bx.type='button';bx.textContent='⬇ Excel';bx.style.marginLeft='6px';bx.onclick=function(){SMPtblDownload(t,'xlsx',bx)};d.appendChild(bx)}
        w.parentNode.insertBefore(d,w)}
      else if(!vis&&has)p.remove();
    });
    [].forEach.call(document.querySelectorAll('svg[viewBox]'),function(sv){      // charts: any wide svg (not the small icons)
      var vb=(sv.getAttribute('viewBox')||'').split(/[\s,]+/).map(Number);
      if(sv.closest('.smp-img,nav,button,.nav,#nav,.buyers')||!(vb[2]>=300))return;
      var p=sv.previousElementSibling,has=p&&p.classList&&p.classList.contains('smp-img'),vis=sv.getBoundingClientRect().width>200;
      if(vis&&!has){var d=document.createElement('div');d.className='smp-img';var b=document.createElement('button');b.type='button';b.textContent='📷 Share chart image';b.onclick=function(){svgShare(sv,b)};d.appendChild(b);sv.parentNode.insertBefore(d,sv)}
      else if(!vis&&has)p.remove();
    });
  }
  function later(){clearTimeout(tm);tm=setTimeout(scan,500)}
  window.smpTableImage=draw;
  function init(){scan();new MutationObserver(later).observe(document.body,{childList:true,subtree:true,attributes:true,attributeFilter:['style','class','hidden']})}
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',init);else init();
})();

/* Market-change alarm: a sound (and a short message) when the state of an index / commodity changes, e.g. Wait -> Call strong.
   Pages call SMPAlert.check([{k,n,s,live}]) after every refresh. Works only while the page is open (a phone may pause a hidden tab). */
(function(){
  var MUTED={GOLD:1,SILVER:1};      // same as the Telegram alerts: Nifty, Sensex, Gold mini and Silver mini (16 Dec 2026)
  var KEY='smpalert',on=false,ac=null,prev={},pend={},recent=[],btn=null,box=null,tm=null;
  try{on=localStorage.getItem(KEY)==='1'}catch(e){}
  function ctx(){try{if(!ac){var C=window.AudioContext||window.webkitAudioContext;if(C)ac=new C()}if(ac&&ac.state==='suspended')ac.resume()}catch(e){}return ac}
  function beep(f,t0,d,type,vol){var c=ctx();if(!c)return;var o=c.createOscillator(),g=c.createGain();o.type=type||'sine';o.frequency.value=f;o.connect(g);g.connect(c.destination);
    var t=c.currentTime+t0;g.gain.setValueAtTime(0.0001,t);g.gain.exponentialRampToValueAtTime(vol||0.4,t+0.02);g.gain.exponentialRampToValueAtTime(0.0001,t+d);o.start(t);o.stop(t+d+0.05)}
  function play(kind){
    if(kind==='up'){beep(660,0,.18);beep(880,.2,.18);beep(1100,.4,.3)}
    else if(kind==='down'){beep(880,0,.18,'square',.25);beep(660,.2,.18,'square',.25);beep(440,.4,.3,'square',.25)}
    else if(kind==='side'){beep(420,0,.35,'triangle',.5);beep(420,.5,.35,'triangle',.5)}
    else beep(600,0,.2)}
  function kindOf(s){return s==='Call strong'?'up':s==='Put strong'?'down':s==='Sideways'?'side':'soft'}
  function ui(){
    if(btn)return;var st=document.createElement('style');
    st.textContent='#smpal{position:fixed;right:10px;bottom:10px;z-index:9999;font:600 12px system-ui,sans-serif;display:flex;flex-direction:column;align-items:flex-end;gap:4px}#smpal button{padding:7px 12px;border-radius:16px;border:1px solid var(--bd,#cbd5e1);background:var(--card,#fff);color:var(--pri,#1d4ed8);font:600 12px system-ui,sans-serif;cursor:pointer;box-shadow:0 2px 8px rgba(0,0,0,.18)}#smpal .m{max-width:260px;background:var(--card,#fff);color:var(--fg,#111);border:1px solid var(--bd,#cbd5e1);border-radius:10px;padding:6px 9px;box-shadow:0 2px 8px rgba(0,0,0,.18);font-weight:500}#smpal .m b{display:block}';
    document.head.appendChild(st);box=document.createElement('div');box.id='smpal';box.innerHTML='<div class="m" style="display:none"></div><button type="button"></button><button type="button" class="tst">🔊 Test sound</button>';
    document.body.appendChild(box);btn=box.querySelector('button');btn.onclick=toggle;var tb=box.querySelector('.tst'),ti=0,tk=['up','down','side'],tn=['Call strong (rising tune)','Put strong (falling buzz)','Sideways (two low beeps)'];tb.onclick=function(){ctx();play(tk[ti]);show('Test sound '+(ti+1)+'/3',tn[ti]+'. Tap again for the next one. No sound? Raise the volume and switch off silent mode.');ti=(ti+1)%3};paint()}
  function paint(){if(btn)btn.textContent=on?'🔔 Alarm on (tap to turn off)':'🔕 Alarm off (tap to turn on)'}
  function toggle(){on=!on;try{localStorage.setItem(KEY,on?'1':'0')}catch(e){}if(on){ctx();play('soft');try{if(window.Notification&&Notification.permission==='default')Notification.requestPermission()}catch(e){}show('Alarm is on','You will hear a sound when the market changes. Keep this page open and the sound up.')}else show('Alarm is off','')
    paint()}
  function show(t,m,keep){ui();var d=box.querySelector('.m');if(!t){d.style.display='none';return}d.innerHTML='<b>'+t+'</b>'+(m||'');d.style.display='block';clearTimeout(tm);if(!keep)tm=setTimeout(function(){d.style.display='none'},12000)}
  // the browser keeps sound blocked until the page gets one click/tap after it opens: say so while the alarm is on
  var blocked=false;function chk(){if(!on)return;var c=ctx();if(c&&c.state!=='running'){blocked=true;show('🔇 Click anywhere on the page once','The alarm is on, but the browser blocks sound until you click this page once after opening or refreshing it.',true)}}
  function fire(n,p,s){
    var now=new Date(),hm=('0'+now.getHours()).slice(-2)+':'+('0'+now.getMinutes()).slice(-2),msg=hm+'  '+n+': '+p+' → '+s;
    recent.unshift(msg);recent=recent.slice(0,4);
    if(!on)return;
    play(kindOf(s));try{if(navigator.vibrate)navigator.vibrate([200,100,200])}catch(e){}
    show('Market changed',recent.join('<br>'));
    try{if(document.hidden&&window.Notification&&Notification.permission==='granted')new Notification('Market changed',{body:msg})}catch(e){}}
  window.SMPAlert={
    check:function(list){ui();
      (list||[]).forEach(function(x){if(!x||!x.live||!x.s||MUTED[x.k])return;
        var p=prev[x.k];if(p===undefined){prev[x.k]=x.s;return}
        if(x.s===p){delete pend[x.k];return}
        var q=pend[x.k];if(q&&q.s===x.s)q.c++;else pend[x.k]=q={s:x.s,c:1};
        if(q.c>=2){fire(x.n,p,x.s);prev[x.k]=x.s;delete pend[x.k]}})},
    test:function(k){play(k||'up')}};
  // a saved "on" needs one tap on the page before the browser lets sound play
  ['click','touchstart','keydown'].forEach(function(e){document.addEventListener(e,function(){if(on){var c=ctx();if(blocked){blocked=false;show('🔔 Sound allowed','You will hear the alarm when the market changes. Keep this page open (another tab is fine).')}}},{once:true,passive:true})});
  function start(){ui();setTimeout(chk,1500)}
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',start);else start();
})();


/* Chart labels on the right: spread them so they never overlap or run off the bottom. L = [{py (line y), ly (label y, set here)}] sorted by py. */
function SMPspread(L,top,bot,gap){var last=top-gap,i;L.forEach(function(l){l.ly=Math.max(l.py,last+gap);last=l.ly});var nx=bot+gap;for(i=L.length-1;i>=0;i--){if(L[i].ly>nx-gap)L[i].ly=nx-gap;nx=L[i].ly}}

/* "Move my settings": everything this browser saved for the app (lot sizes, My trades, watchlist, funds, alarm ...) as one code,
   to copy from the old address and paste on the new one (each web address keeps its own browser storage). */
(function(){
  function all(){var o={};try{for(var i=0;i<localStorage.length;i++){var k=localStorage.key(i);o[k]=localStorage.getItem(k)}}catch(e){}return o}
  function enc(o){return 'SMP1:'+btoa(unescape(encodeURIComponent(JSON.stringify(o))))}
  function dec(t){t=String(t||'').trim().replace(/\s+/g,'');if(t.indexOf('SMP1:')!==0)throw new Error('This is not a settings code from the app.');return JSON.parse(decodeURIComponent(escape(atob(t.slice(5)))))}
  function open(){
    var o=all(),n=Object.keys(o).length,code=enc(o),mob=/Android|iPhone|iPad|iPod|Mobile/i.test(navigator.userAgent);
    var w=document.createElement('div');w.id='smpmv';
    w.innerHTML='<div class="smpmv-box" role="dialog" aria-label="Move my settings"><b style="font-size:17px">Move my settings</b>'+
      '<p class="mut" style="margin:6px 0 10px">Lot sizes, My trades, watchlist, funds and other choices are saved in this browser for this web address only. Copy the code here, then open the app on its new address and paste it there.</p>'+
      '<div style="font-weight:600;margin-bottom:4px">1. On the old address: copy your code <span class="mut" style="font-weight:400">('+n+' saved items)</span></div>'+
      '<textarea readonly rows="3" style="width:100%;box-sizing:border-box;font-size:12px">'+code+'</textarea>'+
      '<div style="display:flex;gap:6px;flex-wrap:wrap;margin:6px 0 14px"><button type="button" data-a="copy">Copy code</button>'+(mob&&navigator.share?'<button type="button" data-a="send">Send to myself (Telegram / WhatsApp)</button>':'')+'</div>'+
      '<div style="font-weight:600;margin-bottom:4px">2. On the new address: paste the code and restore</div>'+
      '<textarea rows="3" placeholder="Paste the code (starts with SMP1:)" style="width:100%;box-sizing:border-box;font-size:12px"></textarea>'+
      '<div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:6px"><button type="button" data-a="restore">Restore my settings</button><button type="button" data-a="close">Close</button></div>'+
      '<div class="smpmv-msg mut" style="margin-top:8px"></div></div>';
    document.body.appendChild(w);
    var ta=w.querySelectorAll('textarea'),msg=w.querySelector('.smpmv-msg'),say=function(t,ok){msg.textContent=t;msg.style.color=ok?'var(--up)':'var(--dn)'};
    w.onclick=function(e){var a=e.target.getAttribute&&e.target.getAttribute('data-a');if(e.target===w||a==='close'){w.remove();return}
      if(a==='copy'){ta[0].select();(navigator.clipboard?navigator.clipboard.writeText(code):Promise.reject()).then(function(){say('Copied. Now open the new address, tap "Move my settings" there and paste.',1)},function(){try{document.execCommand('copy');say('Copied.',1)}catch(x){say('Select the code and copy it by hand.')}})}
      if(a==='send'){navigator.share({text:code}).catch(function(){})}
      if(a==='restore'){try{var d=dec(ta[1].value),k=Object.keys(d);if(!k.length)throw new Error('The code is empty.');k.forEach(function(x){localStorage.setItem(x,d[x])});say('Restored '+k.length+' items. Reloading…',1);setTimeout(function(){location.reload()},900)}catch(x){say('Could not restore: '+x.message)}}};
  }
  function add(){if(document.getElementById('smpmvb'))return;var d=document.createElement('div');d.className='smpmv-foot';d.style.cssText='text-align:center;margin:18px 0 6px;position:relative;z-index:61';
    d.innerHTML='<button type="button" id="smpmvb" style="font-size:13px">⇄ Move my settings</button>';document.body.appendChild(d);document.getElementById('smpmvb').onclick=open;
    var st=document.createElement('style');st.textContent='@media (max-width:819px){.smpmv-foot{margin-bottom:70px !important}}#smpmv{position:fixed;inset:0;z-index:100000;background:rgba(10,20,40,.45);display:flex;align-items:flex-start;justify-content:center;padding:6vh 12px;overflow:auto}.smpmv-box{background:var(--card,#fff);color:var(--fg,#111);border-radius:14px;padding:16px;max-width:520px;width:100%;box-shadow:0 10px 40px rgba(0,0,0,.25)}';document.head.appendChild(st)}
  window.SMPmove=open;
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',add);else add();
})();

/* Charges boxes (tentative rates): locked by default so nothing changes by a stray tap; "✎ Change rates" unlocks, "✓ Done" locks again.
   The rates you save are kept as before (they live in this browser). */
(function(){
  var edit=false,tm=null;
  function apply(){
    [].forEach.call(document.querySelectorAll('input[data-chg],input[data-sch]'),function(inp){
      var box=inp.closest('div');if(!box||box.__chgSeen===edit)return;box.__chgSeen=edit;
      box.classList.toggle('chg-locked',!edit);
      [].forEach.call(box.querySelectorAll('input[data-chg],input[data-sch]'),function(i){i.readOnly=!edit;i.tabIndex=edit?0:-1});
      var b=box.querySelector('.chg-tgl');
      if(!b){b=document.createElement('button');b.type='button';b.className='chg-tgl';box.appendChild(b);b.onclick=function(e){e.preventDefault();edit=!edit;apply2()}}
      b.textContent=edit?'✓ Done':'✎ Change rates';
    })}
  function apply2(){[].forEach.call(document.querySelectorAll('.chg-tgl'),function(b){var bx=b.parentNode;if(bx)bx.__chgSeen=null});apply()}
  function later(){clearTimeout(tm);tm=setTimeout(apply,120)}
  var st=document.createElement('style');
  st.textContent='.chg-locked{gap:4px 10px !important}.chg-locked label{font-size:12px !important;white-space:nowrap}.chg-locked input{border:0 !important;background:transparent !important;outline:0 !important;min-height:0 !important;height:auto !important;width:auto !important;max-width:64px;padding:0 2px !important;font-size:13px !important;font-weight:600;color:var(--fg) !important;pointer-events:none;box-shadow:none !important}.chg-locked [data-chgreset],.chg-locked #schreset{display:none !important}.chg-tgl{min-height:30px !important;padding:4px 14px !important;font-size:13px !important;font-weight:600 !important;border-radius:999px !important;width:auto !important;flex:0 0 auto !important;cursor:pointer !important;background:var(--pri-soft,#eaf0ff) !important;color:var(--pri,#1e4fd6) !important;border:1px solid var(--pri,#1e4fd6) !important;opacity:1 !important}.chg-tgl:hover{background:var(--pri,#1e4fd6) !important;color:#fff !important}';
  function init(){document.head.appendChild(st);apply();new MutationObserver(later).observe(document.body,{childList:true,subtree:true})}
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',init);else init();
})();

document.addEventListener('click',function(e){var b=e.target.closest&&e.target.closest('button[data-optclr]');if(!b)return;var k=b.dataset.optclr;delete SMPOPT.saved[k];delete SMPOPT.sel[k];optSave();var x=document.getElementById('optbox-'+k);if(x)x.innerHTML=optInner(k)});

/* ✏️ Draw: horizontal / vertical lines you place yourself (kept for each chart, and for each strike on option charts).
   Touching or moving over any candle chart shows a crosshair with the time, the price and that candle's open/high/low/close. */
function zRedraw(w){var k=w.dataset.zk;var bars=w.querySelectorAll(':scope>.zbar');bars.forEach(function(b){b.remove()});w.insertAdjacentHTML('afterbegin',zbar(k));w.querySelector('.zcs').innerHTML=zdraw(k)}
document.addEventListener('click',function(e){var b=e.target.closest&&e.target.closest('button[data-dw]');if(!b)return;var w=b.closest('.zc');if(!w)return;var k=w.dataset.zk,a=b.dataset.dw,D=SMPDRAW[k]=SMPDRAW[k]||{};
  if(a==='go')D.m=D.m?null:'h';else if(a==='done')D.m=null;else if(a==='clr'){udSave(k,{h:[],v:[]})}else D.m=a;zRedraw(w)});
function svgPt(svg,e){var r=svg.getBoundingClientRect(),g=svg.dataset.g.split(',').map(Number),sc=g[4]/r.width;return {x:(e.clientX-r.left)*sc,y:(e.clientY-r.top)*sc,g:g}}
function xInfo(svg,p){var g=p.g,ML=g[0],MR=g[1],MT=g[2],MB=g[3],W=g[4],Hh=g[5],hi=g[6],lo=g[7],n=g[8],pw=(W-ML-MR)/n;
  if(p.x<ML||p.x>W-MR||p.y<MT||p.y>Hh-MB)return null;var i=Math.max(0,Math.min(n-1,Math.floor((p.x-ML)/pw)));
  return {i:i,x:ML+i*pw+pw/2,y:p.y,v:hi-(p.y-MT)/(Hh-MT-MB)*(hi-lo),t:svg.dataset.t.split(',')[i],q:(svg.dataset.ohlc.split(',')[i]||'').split(' '),g:g}}
function xDraw(svg,X){var old=svg.querySelector('.xh');if(old)old.remove();if(!X)return;var g=X.g,ML=g[0],MR=g[1],MT=g[2],MB=g[3],W=g[4],Hh=g[5],fs=W<500?13:12,
  f=function(v){v=+v;return isFinite(v)&&v!==0||v===0?v.toLocaleString('en-IN',{maximumFractionDigits:Math.abs(v)>=1000?0:Math.abs(v)>=100?1:2}):'-'},q=X.q,
  txt=X.t+(q[0]!==''&&q[0]!=null?'  O '+f(q[0])+' H '+f(q[1])+' L '+f(q[2])+' C '+f(q[3]):'  no trade'),tw=txt.length*fs*0.56+12,tx=Math.min(Math.max(ML,X.x-tw/2),W-MR-tw);
  var h='<g class="xh" pointer-events="none"><line x1="'+X.x+'" x2="'+X.x+'" y1="'+MT+'" y2="'+(Hh-MB)+'" stroke="#334" stroke-width="0.8" stroke-dasharray="3 3"/><line x1="'+ML+'" x2="'+(W-MR)+'" y1="'+X.y+'" y2="'+X.y+'" stroke="#334" stroke-width="0.8" stroke-dasharray="3 3"/>'+
    '<rect x="'+(W-MR+2)+'" y="'+(X.y-fs*0.75)+'" width="'+(fs*7.4)+'" height="'+(fs*1.5)+'" rx="3" fill="#1e293b"/><text x="'+(W-MR+6)+'" y="'+(X.y+fs*0.38)+'" font-size="'+fs+'" fill="#fff" font-weight="600">'+f(X.v)+' · '+X.t+'</text>'+
    '<rect x="'+(X.x-fs*1.7)+'" y="'+(Hh-MB+2)+'" width="'+(fs*3.4)+'" height="'+(fs*1.35)+'" rx="3" fill="#1e293b"/><text x="'+X.x+'" y="'+(Hh-MB+2+fs*1.02)+'" font-size="'+(fs-1)+'" text-anchor="middle" fill="#fff" font-weight="700">'+X.t+'</text>'+'<rect x="'+tx+'" y="'+(MT)+'" width="'+tw+'" height="'+(fs*1.6)+'" rx="4" fill="#1e293b" opacity=".92"/><text x="'+(tx+6)+'" y="'+(MT+fs*1.15)+'" font-size="'+fs+'" fill="#fff">'+txt+'</text></g>';
  svg.insertAdjacentHTML('beforeend',h)}
document.addEventListener('pointermove',function(e){if(e.pointerType==='touch')return;var svg=e.target.closest&&e.target.closest('svg.smpc');document.querySelectorAll('svg.smpc .xh').forEach(function(x){if(!svg||!svg.contains(x))x.remove()});if(!svg)return;xDraw(svg,xInfo(svg,svgPt(svg,e)))});
document.addEventListener('click',function(e){var svg=e.target.closest&&e.target.closest('svg.smpc');if(!svg)return;var w=svg.closest('.zc'),X=xInfo(svg,svgPt(svg,e));if(!X)return;
  var k=w&&w.dataset.zk,D=k&&SMPDRAW[k];if(D&&D.m){var ud=SMPud(k);ud={h:(ud.h||[]).slice(),v:(ud.v||[]).slice()};
    if(D.m==='h'){var d=Math.abs(X.v)>=1000?0:Math.abs(X.v)>=100?1:2;ud.h.push({v:+X.v.toFixed(d),t:X.t});if(ud.h.length>6)ud.h.shift()}else{if(ud.v.indexOf(X.t)<0)ud.v.push(X.t);if(ud.v.length>6)ud.v.shift()}
    udSave(k,ud);w.querySelector('.zcs').innerHTML=zdraw(k);return}
  xDraw(svg,X)});

/* market open? NSE 9:15 am-3:30 pm, MCX 9:00 am-11:30 pm (11:55 pm Nov-Mar), Monday-Friday, India time */
window.SMPmktOpen=function(mkt){var n=new Date(),i=new Date(n.getTime()+(330+n.getTimezoneOffset())*60000),d=i.getDay(),m=i.getMonth(),t=i.getHours()*60+i.getMinutes();
  if(d===0||d===6)return false;if(mkt==='MCX')return t>=540&&t<=((m>=10||m<=2)?1435:1410);return t>=555&&t<=930};
window.SMPclosedTxt=function(last){return 'MARKET CLOSED'+(last?'<br><span style="font-weight:500;opacity:.8">last: '+last.replace(/<[^>]+>/g,' ').replace(/\s+/g,' ').trim()+'</span>':'')};

/* Signal log: how many times the top box showed each state today, for how long, and at what times */
window.SMPsigLogHtml=function(H,keys,upW,dnW){upW=upW||'CALL';dnW=dnW||'PUT';
  var SW=false;try{SW=localStorage.getItem('smp-slweak')==='1'}catch(e){}
  /* strong only (default): weak states count as WAIT, and back-to-back WAIT lines are joined into one */
  var strongOnly=function(x){if(SW||!x||!x.pts)return x;var P=[];x.pts.forEach(function(p){var st=/strong$/.test(p[1])?p[1]:'WAIT',L=P[P.length-1];
      if(L&&L[1]===st){if(p[3]!=null)L[3]=L[3]==null?p[3]:Math.max(L[3],p[3]);if(p[4]!=null)L[4]=L[4]==null?p[4]:Math.min(L[4],p[4]);
        var a=L[5],b=p[5];if(a&&b&&a.k===b.k){['c','p'].forEach(function(q){if(b[q+'1']!=null)a[q+'1']=b[q+'1'];if(b[q+'h']!=null)a[q+'h']=Math.max(a[q+'h']==null?-1e18:a[q+'h'],b[q+'h']);if(b[q+'l']!=null)a[q+'l']=Math.min(a[q+'l']==null?1e18:a[q+'l'],b[q+'l']);if(a[q+'0']==null&&b[q+'0']!=null)a[q+'0']=b[q+'0']})}else if(!a&&b)L[5]=JSON.parse(JSON.stringify(b));}
      else{var c=JSON.parse(JSON.stringify(p));c[1]=st;P.push(c)}});return {date:x.date,pts:P,last:x.last,lp:x.lp}};
  H=H||{};var H0=H,H2={};Object.keys(H).forEach(function(k){H2[k]=strongOnly(H[k])});H=H2;
  var ST=SW?[upW+' strong',upW+' weak',dnW+' strong',dnW+' weak','WAIT']:[upW+' strong',dnW+' strong','WAIT'],
    COL={};COL[upW+' strong']=['#0a7a3d','#fff'];COL[upW+' weak']=['#d7f3e1','#0a5c2f'];COL[dnW+' strong']=['#c0392b','#fff'];COL[dnW+' weak']=['#fde2df','#9b2c20'];COL.WAIT=['#fff1dc','#9a4f00'];
  var mn=function(a){var p=String(a).split(':');return (+p[0])*60+(+p[1])},du=function(m){return m>=60?Math.floor(m/60)+' h'+(m%60?' '+(m%60)+' min':''):m+' min'},
    fx=function(v){return Number(v).toLocaleString('en-IN',{maximumFractionDigits:Math.abs(v)>=1000?1:2})},chip=function(st,txt){var c=COL[st]||['#eee','#333'];return '<span style="display:inline-block;padding:2px 7px;border-radius:6px;background:'+c[0]+';color:'+c[1]+';font-weight:600;font-size:12px;white-space:nowrap">'+txt+'</span>'};
  var h='',any=false;
  keys.forEach(function(kl){var x=H&&H[kl[0]];if(!x||!x.pts||!x.pts.length)return;any=true;var P=x.pts,cnt={},tm={};
    P.forEach(function(p,i){var e=i+1<P.length?mn(P[i+1][0]):mn(x.last||p[0]);cnt[p[1]]=(cnt[p[1]]||0)+1;tm[p[1]]=(tm[p[1]]||0)+Math.max(0,e-mn(p[0]))});
    h+='<div style="margin:8px 0 10px"><b>'+kl[1]+'</b> <span class="mut" style="font-size:11px">'+P[0][0]+' to '+(x.last||'')+' · '+((P.length-1)?(P.length-1)+' change'+(P.length>2?'s':''):'no change yet')+'</span>'+
      '<div style="display:flex;flex-wrap:wrap;gap:6px;margin:5px 0">'+ST.map(function(st){return '<span style="display:inline-flex;align-items:center;gap:4px;border:1px solid var(--bd);border-radius:8px;padding:2px 6px;font-size:12px">'+chip(st,st)+' <b>'+(cnt[st]||0)+'×</b>'+(tm[st]?' <span class="mut">'+du(tm[st])+'</span>':'')+'</span>'}).join('')+'</div>'+
      '<div style="font-size:12px;margin-top:4px">'+P.map(function(p,i){var nx=P[i+1],en=nx?nx[0]:(x.last||''),a=p[2],b=nx?nx[2]:x.lp,mv='';
        if(a!=null&&b!=null){var d=b-a;mv=' <b>'+fx(a)+' → '+fx(b)+'</b> <span style="color:'+(d>=0?'#0a7a3d':'#c0392b')+';font-weight:700">('+(d>=0?'+':'')+fx(d)+' pts)</span>'+(p[3]!=null&&p[4]!=null&&p[3]!==p[4]?' <span class="mut">high '+fx(p[3])+' · low '+fx(p[4])+'</span>':'')}
        var O=p[5],ol='';if(O&&O.k!=null){var sides=/^(CALL|BUY)/.test(p[1])?['c']:/^(PUT|SELL)/.test(p[1])?['p']:['c','p'];
          ol=sides.map(function(q){var a0=O[q+'0'],a1=O[q+'1'];if(a0==null||a1==null)return '';var dd=a1-a0;
            return '<div style="margin-left:14px;font-size:12px">↳ option '+fx(O.k)+' '+(q==='c'?'CE':'PE')+(O.from?' <span class="mut">(from '+O.from+')</span>':'')+': <b>'+fx(a0)+' → '+fx(a1)+'</b> <span style="color:'+(dd>=0?'#0a7a3d':'#c0392b')+';font-weight:700">('+(dd>=0?'+':'')+fx(dd)+(a0?', '+(dd>=0?'+':'')+(dd/a0*100).toFixed(0)+'%':'')+')</span>'+(O[q+'h']!=null&&O[q+'h']!==O[q+'l']?' <span class="mut">high '+fx(O[q+'h'])+' · low '+fx(O[q+'l'])+'</span>':'')+'</div>'}).join('')}
        return '<div style="padding:4px 0;border-top:1px dashed var(--bd)"><span class="mut" style="display:inline-block;min-width:92px">'+p[0]+' – '+en+'</span> '+chip(p[1],p[1])+mv+ol+'</div>'}).join('')+'</div></div>'});
  var TBL=window.SMPsigTable?SMPsigTable(H0,keys,upW,dnW):'';
  return '<b>Signal log today</b> <span class="mut" style="font-size:12px">· every CALL/BUY and PUT/SELL period (strong and weak), with the option strike, points moved and the high–low while it lasted</span>'+TBL+
    '<details style="margin-top:8px"'+(window.__sltl?' open':'')+' ontoggle="window.__sltl=this.open"><summary style="cursor:pointer;font-weight:600">Full timeline with WAIT periods and counts</summary>'+
    '<label style="display:block;font-size:12px;cursor:pointer;margin:6px 0"><input type="checkbox" style="width:16px;height:16px;min-height:0;padding:0;margin:0 4px 0 0;vertical-align:middle" data-slweak'+(SW?' checked':'')+'> show weak too'+(SW?'':' (now: strong only, weak counts as WAIT)')+'</label>'+
    (any?h:'<div class="mut" style="margin-top:6px">Nothing yet today. The log starts with the first scan in market hours.</div>')+'</details>'};

/* Initial Balance (IB): the high and low of the first hour (NSE 9:15-10:15, MCX 9:00-10:00).
   After the first hour: inside = range-bound; a break above/below often runs to 1.5x and 2x the IB size. */
window.SMPib=function(c,mkt){if(!c||!c.t||!c.t.length)return null;var a=mkt==='MCX'?'09:00':'09:15',b=mkt==='MCX'?'10:00':'10:15',h=-Infinity,l=Infinity,n=0;
  for(var i=0;i<c.t.length;i++){var t=c.t[i];if(t>=a&&t<b&&c.h[i]!=null){h=Math.max(h,c.h[i]);l=Math.min(l,c.l[i]);n++}}
  if(!n)return null;var last=null,lt='';for(var j=c.t.length-1;j>=0;j--)if(c.c[j]!=null){last=c.c[j];lt=c.t[j];break}
  var done=lt>=b,r=h-l,up=null,dn=null;for(var k=0;k<c.t.length;k++){if(c.t[k]<b||c.c[k]==null)continue;if(up==null&&c.h[k]>h)up=c.t[k];if(dn==null&&c.l[k]<l)dn=c.t[k]}
  var dh=Math.max.apply(null,c.h.filter(function(v){return v!=null})),dl=Math.min.apply(null,c.l.filter(function(v){return v!=null})),dr=dh-dl;
  return {h:h,l:l,r:r,done:done,last:last,up:up,dn:dn,a:a,b:b,dr:dr,x15h:h+r*0.5,x15l:l-r*0.5,x2h:h+r,x2l:l-r}};
window.SMPibLines=function(c,mkt){var I=SMPib(c,mkt);if(!I)return [];var L=[{y:I.h,n:'IB high',col:'#0369a1'},{y:I.l,n:'IB low',col:'#0369a1'}];
  if(I.done&&I.last!=null){if(I.last>I.h||I.up)L.push({y:I.x15h,n:'IB 1.5x up',col:'#0ea5e9'},{y:I.x2h,n:'IB 2x up',col:'#0ea5e9'});if(I.last<I.l||I.dn)L.push({y:I.x15l,n:'IB 1.5x down',col:'#0ea5e9'},{y:I.x2l,n:'IB 2x down',col:'#0ea5e9'})}return L};
window.SMPibTxt=function(c,mkt){var I=SMPib(c,mkt);if(!I)return 'starts at '+(mkt==='MCX'?'9:00':'9:15');var f=function(v){return Math.round(v).toLocaleString('en-IN')},
  s=f(I.l)+' – '+f(I.h)+' ('+f(I.r)+' pts'+(I.done?'':', still forming till '+I.b)+')';if(!I.done)return s;
  var w=I.last>I.h?'<b style="color:#0a7a3d">above IB high</b> — buyers in control'+(I.last>=I.x2h?', past 2x':I.last>=I.x15h?', past 1.5x (next 2x '+f(I.x2h)+')':' (next 1.5x '+f(I.x15h)+')'):
    I.last<I.l?'<b style="color:#c0392b">below IB low</b> — sellers in control'+(I.last<=I.x2l?', past 2x':I.last<=I.x15l?', past 1.5x (next 2x '+f(I.x2l)+')':' (next 1.5x '+f(I.x15l)+')'):
    '<b>inside IB</b>'+(I.up&&I.dn?' — broke both sides, back inside (choppy)':I.up?' — broke above at '+I.up+' but came back (failed break)':I.dn?' — broke below at '+I.dn+' but came back (failed break)':' — range-bound so far');
  var out=I.last>I.h||I.last<I.l,ty=I.dr<=I.r*1.15?'range day so far':I.dr>=I.r*2?(out?'trend day':'wide swings on both sides'):'';
  return s+' · now '+w+(I.up&&I.last>I.h?' (broke at '+I.up+')':'')+(I.dn&&I.last<I.l?' (broke at '+I.dn+')':'')+(ty?' · '+ty:'')};

document.addEventListener('change',function(e){if(!e.target.matches||!e.target.matches('input[data-slweak]'))return;try{localStorage.setItem('smp-slweak',e.target.checked?'1':'0')}catch(x){}
  if(window.SMPslogRedraw)SMPslogRedraw()});

/* one-line analysis for a card: signal, IB, VWAP, yesterday's value area, sideways, and how the current state has moved */
window.SMPline=function(a){var f=function(v){return v==null?'-':Math.round(v).toLocaleString('en-IN')},P=[],px=a.px;
  var sg=a.sig==='CE'||a.sig==='BUY'?a.up:a.sig==='PE'||a.sig==='SELL'?a.dn:'WAIT',strong=/strong/.test(a.str||''),
    col=sg===a.up?'#0a7a3d':sg===a.dn?'#c0392b':'#9a4f00';
  P.push('<b style="color:'+col+'">'+sg+(sg!=='WAIT'?(strong?' strong':' weak'):'')+'</b>');
  var I=a.c&&window.SMPib?SMPib(a.c,a.mkt):null;
  if(I&&px!=null){if(!I.done)P.push('IB forming');else P.push(px>I.h?'<span class="up">above IB high '+f(I.h)+'</span>':px<I.l?'<span class="dn">below IB low '+f(I.l)+'</span>':'inside IB '+f(I.l)+'–'+f(I.h))}
  if(a.vwap&&px!=null)P.push(px>=a.vwap?'above VWAP':'below VWAP');
  var m=a.mp||{};if(m.y_vah&&m.y_val&&px!=null)P.push(px>m.y_vah?'above yesterday\'s value':px<m.y_val?'below yesterday\'s value':'inside yesterday\'s value');
  if(a.side)P.push('<span class="dn">sideways</span>');
  var h=a.sh;if(h&&h.pts&&h.pts.length){var L=h.pts[h.pts.length-1],d=(h.lp!=null&&L[2]!=null)?h.lp-L[2]:null;
    P.push(L[1]+' since '+L[0]+(d!=null?' (<span class="'+(d>=0?'up':'dn')+'">'+(d>=0?'+':'')+f(d)+' pts</span>)':''))}
  var adv=sg==='WAIT'?'no trade now':!I||!I.done?'first hour: keep size small':((sg===a.up&&px>I.h)||(sg===a.dn&&px<I.l))?(strong?'trend with the break: good setup':'with the break, but weak'):((sg===a.up&&px<I.l)||(sg===a.dn&&px>I.h))?'against the IB break: avoid':'inside IB: range trade, small size';
  return '<div style="margin:2px 0 8px;padding:6px 10px;background:#f6f8fc;border:1px solid var(--bd);border-radius:10px;font-size:13px;line-height:1.5"><b>In one line:</b> '+P.join(' · ')+' → <b>'+adv+'</b></div>'};

/* Signal log as one table (for sharing): every CALL/BUY and PUT/SELL period of today, strong and weak, WAIT left out */
window.SMPVG_PCT=0.35;window.SMPsigTable=function(H,keys,upW,dnW){upW=upW||'CALL';dnW=dnW||'PUT';H=H||{};
  var FL={};try{FL=JSON.parse(localStorage.getItem('smp-slf-'+upW)||'{}')||{}}catch(e){}var fs=FL.s||'ALL',fn=FL.n||'ALL',
    ok=function(st,k){return (fn==='ALL'||fn===k)&&((fs==='ALL'&&st!=='WAIT')||fs==='EVERY'||st===fs||(fs==='STRONG'&&/strong$/.test(st))||(fs==='WEAK'&&/weak$/.test(st))||(fs==='UP'&&st.indexOf(upW)===0)||(fs==='DN'&&st.indexOf(dnW)===0))},
    op=function(v,t,cur){return '<option value="'+v+'"'+(v===cur?' selected':'')+'>'+t+'</option>'},
    selS='<select data-slf="s" data-slw="'+upW+'" style="padding:3px 4px;font-weight:600;max-width:150px">'+op('ALL','All signals',fs)+op('EVERY','All incl. WAIT',fs)+op('STRONG','Strong only',fs)+op('WEAK','Weak only',fs)+op('WAIT','WAIT only',fs)+op('UP','All '+upW,fs)+op('DN','All '+dnW,fs)+
      [upW+' strong',upW+' weak',dnW+' strong',dnW+' weak'].map(function(x){return op(x,x,fs)}).join('')+'</select>',
    selN='<select data-slf="n" data-slw="'+upW+'" style="padding:3px 4px;font-weight:600;max-width:130px">'+op('ALL','All',fn)+keys.map(function(kl){return op(kl[0],kl[1],fn)}).join('')+'</select>',bar='';
  var fx=function(v){return v==null?'-':Number(v).toLocaleString('en-IN',{maximumFractionDigits:Math.abs(v)>=1000?0:1})},
    sg=function(d){return d==null?'':'<b class="'+(d>=0?'up':'dn')+'">'+(d>=0?'+':'')+fx(d)+'</b>'},
    mn=function(a){var p=String(a).split(':');return (+p[0])*60+(+p[1])},
    COL={};COL[upW+' strong']=['#0a7a3d','#fff'];COL[upW+' weak']=['#d7f3e1','#0a5c2f'];COL[dnW+' strong']=['#c0392b','#fff'];COL[dnW+' weak']=['#fde2df','#9b2c20'],
    rows=[],tot={};
  keys.forEach(function(kl){var x=H[kl[0]];if(!x||!x.pts)return;var P=x.pts;
    P.forEach(function(p,i){if(!ok(p[1],kl[0]))return;var WT=p[1]==='WAIT';var nx=P[i+1],en=nx?nx[0]:(x.last||''),a=p[2],b=nx?nx[2]:x.lp,d=(a!=null&&b!=null)?b-a:null,
      up=/^(CALL|BUY)/.test(p[1]),O=p[5],q=up?'c':'p',o0=O&&O[q+'0'],o1=O&&O[q+'1'],od=(o0!=null&&o1!=null)?o1-o0:null,c=COL[p[1]]||['#fff1dc','#9a4f00'],dur=Math.max(0,mn(en)-mn(p[0]));
      var t=tot[p[1]]=tot[p[1]]||{n:0,pts:0,opt:0};t.n++;if(d!=null)t.pts+=WT?d:up?d:-d;if(od!=null&&!WT)t.opt+=od;
      rows.push('<tr><td style="text-align:left"><b>'+kl[1]+'</b></td><td><span style="display:inline-block;padding:1px 6px;border-radius:5px;background:'+c[0]+';color:'+c[1]+';font-weight:700;white-space:nowrap">'+p[1]+'</span></td>'+
        '<td style="white-space:nowrap">'+p[0]+'–'+en+' <span class="mut">('+dur+'m)</span>'+(function(){var g=x.vg&&x.vg[p[0]];if(g==null||WT)return '';var far=a&&Math.abs(g)/a*100>=SMPVG_PCT,against=far&&((up&&g>0)||(!up&&g<0));return '<br><span style="font-size:12px;'+(against?'color:#b45309;font-weight:700':'color:#666')+'">'+(against?'⚠ ':'')+'VWAP gap '+(g>=0?'+':'')+fx(g)+(against?' stretched':'')+'</span>'})()+'</td>'+
        '<td style="white-space:nowrap">'+(O&&O.k!=null?(WT?fx(O.k)+(O.c0!=null?'<br><span class="mut">CE '+fx(O.c0)+' → '+fx(O.c1)+'</span>':'')+(O.p0!=null?'<br><span class="mut">PE '+fx(O.p0)+' → '+fx(O.p1)+'</span>':''):fx(O.k)+' '+(up?'CE':'PE')+(o0!=null?'<br><span class="mut">'+fx(o0)+' → '+fx(o1)+'</span>':'')):'-')+'</td>'+
        '<td style="white-space:nowrap">'+(a!=null?fx(a)+' → '+fx(b)+'<br><b class="'+(WT?'':(up?d:-d)>=0?'up':'dn')+'">'+(d>=0?'+':'')+fx(d)+' pts</b>':'-')+(od!=null&&!WT?'<br><span class="mut">option </span>'+sg(od):'')+'</td>'+
        '<td style="white-space:nowrap">'+(p[3]!=null?fx(p[3])+' – '+fx(p[4]):'-')+'</td></tr>')})});
  if(!rows.length)rows.push('<tr><td colspan="6" class="mut">No period matches this choice yet today.</td></tr>');
  var sum=Object.keys(tot).map(function(k){var t=tot[k];return k+': '+t.n+'× · '+(t.pts>=0?'+':'')+fx(t.pts)+(k==='WAIT'?' pts moved':' pts in its direction')+(t.opt?' · option '+(t.opt>=0?'+':'')+fx(t.opt):'')}).join(' &nbsp;|&nbsp; ');
  return bar+'<div class="tw"><table data-share-title="Signal log today'+(fs!=='ALL'?' · '+(fs==='STRONG'?'strong only':fs==='WEAK'?'weak only':fs==='EVERY'?'incl. WAIT':fs==='WAIT'?'WAIT only':fs==='UP'?'all '+upW:fs==='DN'?'all '+dnW:fs):'')+(fn!=='ALL'?' · '+((keys.filter(function(k){return k[0]===fn})[0]||[0,fn])[1]):'')+' ('+new Date().toLocaleDateString('en-IN')+')"><thead><tr><th style="text-align:left">Name<br>'+selN+'</th><th>Signal<br>'+selS+'</th><th>Timing</th><th>Strike (premium)</th><th>Points (start → end)</th><th>High – Low</th></tr></thead><tbody>'+rows.join('')+'</tbody></table></div><div class="mut" style="font-size:12px;margin-top:4px">'+sum+'. Points = price at the start of the signal → price when it changed; "in its direction" counts a fall as a gain for '+dnW+'. VWAP gap = price minus VWAP when the signal started (from 17 Dec); ⚠ stretched = '+upW+' more than '+SMPVG_PCT+'% above VWAP or '+dnW+' more than '+SMPVG_PCT+'% below, often a late entry.</div>'};

document.addEventListener('change',function(e){var t=e.target;if(!t.matches||!t.matches('select[data-slf]'))return;var w=t.dataset.slw,F={};try{F=JSON.parse(localStorage.getItem('smp-slf-'+w)||'{}')||{}}catch(x){}
  F[t.dataset.slf]=t.value;try{localStorage.setItem('smp-slf-'+w,JSON.stringify(F))}catch(x){}if(window.SMPslogRedraw)SMPslogRedraw()});

/* Back to top: a small button at the bottom once the page is scrolled down (all pages) */
(function(){function mk(){if(document.getElementById('smp-top'))return;var b=document.createElement('button');b.id='smp-top';b.type='button';b.setAttribute('aria-label','Back to top');b.textContent='↑ Top';
  b.style.cssText='position:fixed;left:12px;bottom:84px;z-index:60;padding:8px 14px;border-radius:999px;border:1px solid var(--bd,#d0d7e2);background:var(--card,#fff);color:var(--fg,#123);font-weight:600;font-size:13px;box-shadow:0 2px 8px rgba(16,24,40,.15);display:none;width:auto;min-width:0';
  b.onclick=function(){window.scrollTo({top:0,behavior:'smooth'})};document.body.appendChild(b);
  var f=function(){b.style.display=window.scrollY>500?'block':'none'};window.addEventListener('scroll',f,{passive:true});f()}
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',mk);else mk()})();
