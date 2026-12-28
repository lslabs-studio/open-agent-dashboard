/* The gallery and the board share every renderer. Fixture data is supplied only by the gallery. */
(() => {
  'use strict';
  const {tx}=window.BoardLocale;
  const finite = Number.isFinite;
  const dayMs = 86400000;
  const n = (tag, cls='', text=null) => {
    const node = document.createElement(tag);
    node.className = cls;
    if (text != null) node.textContent = text;
    return node;
  };
  function s(tag, attrs) {
    const node = document.createElementNS('http://www.w3.org/2000/svg',tag);
    for (const [key,value] of Object.entries(attrs)) node.setAttribute(key,value);
    return node;
  }
  const date = value => value?.slice(5).replace('-', '/') || '—';
  const number = value => finite(value) ? value.toLocaleString('zh-TW',Math.abs(value)<1&&value?{maximumSignificantDigits:4}:{maximumFractionDigits:2}) : '—';
  const fmt = (value,metric) => number(value) + (metric?.format==='percent' && finite(value) ? '%' : '');
  const signed = value => !finite(value) ? tx('待比較') : (value>0?'+':'')+number(value)+'%';
  function calendar(metric, days) {
    const series = (metric.points || []).filter(p=>Number.isFinite(Date.parse(p.day)))
      .sort((a,b)=>a.day.localeCompare(b.day));
    const end = Date.parse(series.at(-1)?.day);
    if (!finite(end)) return [];
    const first = Math.max(Date.parse(series[0].day),end-(days-1)*dayMs);
    const data = new Map(series.map(p=>[p.day,p.value]));
    const result = [];
    for(let t=first; t<=end; t+=dayMs){
      const day = new Date(t).toISOString().slice(0,10);
      result.push({day, value:finite(data.get(day))?data.get(day):null});
    }
    return result;
  }
  function context(board, active, days) {
    const checks = new Map((board.insights?.checks||[]).map(c=>[c.metric_id,c]));
    const rows = board.metrics.map(m=>{
      const points = calendar(m,days);
      const values = points.filter(p=>finite(p.value));
      return {m,points,values,check:checks.get(m.id)||{},last:points.at(-1)?.value};
    });
    const focus = rows.find(r=>r.m.id===active)||rows.find(r=>r.values.length)||rows[0];
    return {board, rows, focus, days, period:board.insights?.window_days};
  }
  function line(row, filled=false) {
    const points=row.points;
    const values=row.values.map(p=>p.value);
    const low=Math.min(...values), high=Math.max(...values);
    const svg=s('svg',{viewBox:'0 0 300 80',class:'wd-line',preserveAspectRatio:'none','aria-hidden':'true'});
    const series=[];
    let part=[];
    for(const [i,p] of points.entries()){
      if(!finite(p.value)){part=[];continue}
      if(!part.length)series.push(part);
      part.push([points.length>1?4+i*292/(points.length-1):150,high===low?40:73-66*(p.value-low)/(high-low)]);
    }
    for(const segment of series){
      const path='M'+segment.join('L');
      if(filled)svg.append(s('path',{d:path+' V80 H'+segment[0][0]+'Z',fill:'currentColor',opacity:.14}));
      svg.append(s('path',{d:path,stroke:'currentColor','stroke-width':2,'vector-effect':'non-scaling-stroke','stroke-linejoin':'round',fill:'none'}));
      if(segment.length===1 || segment===series.at(-1)){
        const [cx,cy]=segment.at(-1);
        svg.append(s('circle',{cx,cy,r:3,fill:'currentColor'}));
      }
    }
    return svg;
  }
  function label(row){
    return n('span','wd-label',row.m.label);
  }
  function pair(parent, name, value, extra) {
    const node=n('div','wd-pair');
    node.append(n('span','',name),n('b','',value));
    if(extra) node.append(n('small','',extra));
    parent.append(node);
  }
  function chip(value,good) {
    const tone=good==='none'?0:good==='down'?-value:value;
    return n('strong','wd-chip '+(tone<0?'neg':tone>0?'pos':''),signed(value));
  }
  function empty(parent, text=tx('等候資料，收到後自動更新')){
    parent.append(n('div','wd-empty',text));
  }
  function rowEl(parent, ...args){
    const item=n('div','wd-row');
    item.append(...args);
    parent.append(item);
    return item;
  }
  function title(parent,text) { parent.append(n('div','wd-caption',text)) }
  function hero(parent,{focus:r}) {
    rowEl(parent,label(r),chip(r.check.change_pct,r.check.good));
    const value=n('div','wd-big',fmt(r.last,r.m));
    value.append(n('small','',r.m.format==='percent'?'':window.BoardLocale.suffix(r.m.unit)));
    parent.append(value,line(r,true));
    title(parent,date(r.points[0].day)+' — '+date(r.points.at(-1).day)+tx(' · 最新日'));
  }
  function ranks(parent,{rows}) {
    const ranked=rows.filter(r=>finite(r.check.change_pct)).sort((a,b)=>b.check.change_pct-a.check.change_pct);
    if(!ranked.length) return empty(parent,tx('湊齊兩期資料再排名'));
    const base=Math.max(1,...ranked.map(r=>Math.abs(r.check.change_pct)));
    for(const r of ranked){
      const delta=r.check.change_pct;
      const track=n('span','wd-scale');
      const bar=n('i',delta<0?'neg':'pos');
      bar.style.width=Math.abs(delta)*50/base+'%';
      track.append(bar);
      rowEl(parent,label(r),track,chip(delta,r.check.good));
    }
  }
  function period(parent,{focus:r,period:span}) {
    const c=r.check;
    if(!finite(c.current)&&!finite(c.previous)) return empty(parent,c.reason||tx('尚無完整比較期間'));
    rowEl(parent,label(r),chip(c.change_pct,c.good));
    const area=n('div','wd-pairs');
    pair(area,tx('前期'),fmt(c.previous,r.m),date(c.previous_start)+' – '+date(c.previous_end));
    pair(area,tx('本期'),fmt(c.current,r.m),date(c.start)+' – '+date(c.end));
    parent.append(area);
    title(parent,[span?tx('各 ')+span+tx(' 天'):'',c.aggregation,c.unit].filter(Boolean).join(' · '));
  }
  function lines(parent,{rows}) {
    for(const r of rows){
      rowEl(parent,label(r),line(r),n('strong','',fmt(r.last,r.m)));
    }
  }
  function meter(value,secondary=false){
    const track=n('span','wd-track');
    const fill=n('i',secondary?'wd-secondary':'');
    fill.style.width=value+'%';
    track.append(fill);
    return track;
  }
  function duel(parent,{rows}) {
    title(parent,tx('前期 / 本期 · 每列獨立刻度'));
    for(const r of rows){
      const {current,previous}=r.check;
      if(!finite(current)||!finite(previous)||Math.min(current,previous)<0){
        rowEl(parent,label(r),n('span','wd-faint',tx('待比較')));continue;
      }
      const bars=n('span','wd-compare');
      const max=Math.max(current,previous,1);
      bars.append(meter(previous/max*100,true),meter(current/max*100));
      rowEl(parent,label(r),bars,n('strong','',fmt(previous,r.m)+' → '+fmt(current,r.m)));
    }
  }
  function chart(parent, values, labels) {
    const wrap=n('div','wd-bars');
    const numbers=values.filter(finite);
    const min=Math.min(...numbers,0),max=Math.max(...numbers,0),span=max-min||1;
    values.forEach((v,i)=>{
      const col=n('div','wd-col');
      const bar=n('i',!finite(v)?'missing':v<0?'neg':'');
      bar.style.height=(finite(v)?Math.abs(v)*100/span:0)+'%';
      bar.style.bottom=((finite(v)?Math.min(0,v):0)-min)*100/span+'%';
      col.title=labels[i]+' · '+number(v);
      col.append(bar);
      wrap.append(col);
    });
    parent.append(wrap);
  }
  function bars(parent,{focus:r}){
    rowEl(parent,label(r),n('strong','',fmt(r.last,r.m)));
    chart(parent,r.points.map(p=>p.value),r.points.map(p=>p.day));
    title(parent,date(r.points[0].day)+' — '+date(r.points.at(-1).day)+' · '+(r.m.unit||tx('每日值')));
  }
  function gridCell(parent,p,level) {
    const cell=n('span',!finite(p.value)?'missing':'');
    cell.title=p.day+' · '+(finite(p.value)?number(p.value):tx('缺資料'));
    if(finite(p.value))cell.style.setProperty('--level',level+'%');
    parent.append(cell);
  }
  function heat(parent,{focus:r}){
    const values=r.values.map(p=>p.value);
    const min=Math.min(...values),max=Math.max(...values);
    const grid=n('div','wd-heat');
    grid.style.setProperty('--columns',Math.min(14,r.points.length));
    for(const p of r.points)gridCell(grid,p,max===min?65:12+87*(p.value-min)/(max-min));
    rowEl(parent,label(r),n('span','wd-faint',date(r.points[0].day)+' – '+date(r.points.at(-1).day)));
    parent.append(grid);
    rowEl(parent,n('small','',tx('低 ')+fmt(min,r.m)),n('span','wd-ramp'),n('small','',tx('高 ')+fmt(max,r.m)));
  }
  function ready(parent,{board}){
    const total=board.sources.length;
    const done=board.automation?.ready??board.sources.filter(x=>x.status==='ok').length;
    const ratio=total?Math.round(done/total*100):0;
    const ring=n('div','wd-ring');
    ring.style.setProperty('--rate',ratio+'%');
    ring.append(n('strong','',ratio+'%'));
    const text=n('div','wd-group');
    pair(text,tx('來源就緒'),done+' / '+total);
    title(text,total-done?tx('還有 ')+(total-done)+tx(' 個待處理'):tx('全部已就緒'));
    rowEl(parent,ring,text);
  }
  function sources(parent,{board},key) {
    const roles=new Map((board.automation?.roles||[]).map(role=>[role.source_id,role]));
    const statuses={paused:tx('已暫停'),pending:tx('等候交件'),ok:tx('已交件'),error:tx('同步失敗'),auth_required:tx('待授權'),stale:tx('已過期')};
    for(const item of board.sources){
      const role=roles.get(item.id);
      const state=n('span','wd-state '+(item.status==='ok'?'pos':'neg'),role?.status||statuses[item.status]||tx('未確認'));
      const name=role?.label||item.label;
      if(key==='agents'){
        rowEl(parent,n('strong','wd-agent',role?.agent||item.provider),n('span','wd-label',name),state);
      } else {
        rowEl(parent,n('span','wd-label',name),n('small','',item.last_success?.slice(0,10)||tx('尚無紀錄')),state);
      }
    }
  }
  function coverage(parent,{rows},key) {
    for(const r of rows){
      const count=r.values.length, total=r.points.length;
      if(!total){rowEl(parent,label(r),n('span','wd-faint',tx('尚無資料')));continue}
      let bar=meter(100*count/total);
      if(key==='strip'){
        bar=n('div','wd-strip');
        for(const p of r.points)gridCell(bar,p,87);
      }
      rowEl(parent,label(r),bar,n('strong','',count+' / '+total));
    }
    title(parent,tx('實際有值天數 / 已記錄期間天數'));
  }
  function peaks(parent,{focus:r}){
    const sorted=r.values.slice().sort((a,b)=>a.value-b.value);
    const area=n('div','wd-pairs');
    for(const [text,p] of [[tx('最高'),sorted.at(-1)],[tx('最低'),sorted[0]]])pair(area,text,fmt(p.value,r.m),date(p.day));
    parent.append(label(r),area,line(r));
  }
  function weekdays(parent,{focus:r}){
    const groups=Array.from({length:7},()=>[]);
    for(const p of r.values)groups[(new Date(p.day).getUTCDay()+6)%7].push(p.value);
    const labels=[...window.BoardLocale.weekdays];
    title(parent,r.m.label+tx(' · 有值日期的日均值'));
    chart(parent,groups.map(group=>group.length?group.reduce((a,b)=>a+b,0)/group.length:null),labels);
    const axis=n('div','wd-axis');
    for(const text of labels)axis.append(n('span','',text));
    parent.append(axis);
  }
  function ledger(parent,{focus:r}){
    title(parent,r.m.label+tx(' · 最近五天'));
    for(const p of r.points.slice(-5).reverse()){
      rowEl(parent,n('span','',p.day),n('strong','',fmt(p.value,r.m)));
    }
  }
  function pulse(parent,{focus:r}){
    const pts=r.points.slice(-7);
    rowEl(parent,label(r),n('span','wd-faint',tx('最近 ')+pts.length+tx(' 天')));
    const grid=n('div','wd-pairs');
    pair(grid,tx('首日'),fmt(pts[0].value,r.m),date(pts[0].day));
    pair(grid,tx('最新'),fmt(r.last,r.m),date(pts.at(-1).day));
    parent.append(grid);
    const delta=r.last-pts[0].value;
    title(parent,pts.length>1&&finite(pts[0].value)&&finite(r.last)?tx('相差 ')+(delta>0?'+':'')+number(delta)+(r.m.format==='percent'?tx(' 個百分點'):' '+(r.m.unit||'')):tx('尚無法比較'));
  }
  function alerts(parent,{rows,board}){
    const list=rows.filter(r=>r.check.status==='alert');
    const threshold=board.insights?.drop_pct;
    if(!finite(threshold))return empty(parent,tx('未設定跌幅門檻'));
    title(parent,tx('週期跌幅達 ')+threshold+'%');
    if(!list.length){
      const checked=rows.some(r=>finite(r.check.change_pct));
      return empty(parent,checked?tx('已比較的指標均未達門檻'):tx('等待完整的比較資料'));
    }
    for(const r of list){
      rowEl(parent,label(r),chip(r.check.change_pct,r.check.good));
      if(r.check.action)title(parent,r.check.action);
    }
  }
  function slope(parent,{rows}){
    title(parent,tx('前期 → 本期 · 各列獨立比例'));
    for(const r of rows){
      const {previous:a,current:b}=r.check;
      if(!finite(a)||!finite(b)){rowEl(parent,label(r),n('span','wd-faint',tx('待比較')));continue}
      const plot=s('svg',{viewBox:'0 0 140 34',class:'wd-slope','aria-hidden':'true'});
      const offset=(b-a)/Math.max(Math.abs(a),Math.abs(b),1)*12;
      plot.append(s('path',{d:'M5 '+(17+offset)+' L135 '+(17-offset),stroke:'currentColor','stroke-width':2}));
      for(const [cx,cy] of [[5,17+offset],[135,17-offset]])plot.append(s('circle',{cx,cy,r:4,fill:'currentColor'}));
      rowEl(parent,label(r),plot,chip(r.check.change_pct,r.check.good));
    }
  }
  const builders={hero,ranks,duel,lines,bars,heat,ready,agents:sources,health:sources,coverage,peaks,
    days:weekdays,strip:coverage,ledger,pulse,period,alerts,slope};
  const primary=new Set(['hero','period','pulse','ready','bars','lines','heat','peaks','ledger','days']);
  function render(root,spec,ctx,catalog) {
    const cards=[];
    for(const [i,key] of spec.blocks.entries()){
      const card=n('div','wd-card');
      const origin=spec.templates.map(id=>catalog.presets[id]).find(p=>p.blocks.includes(key));
      card.dataset.tone=origin.tone;
      card.dataset.block=key;
      if(!i)card.classList.add('wd-lead');
      if(spec.wide.includes(key))card.classList.add('wd-wide');
      const title=n('div','wd-title',catalog.blocks[key]);
      if(['ranks','hero','duel','slope','alerts'].includes(key)&&ctx.period)title.append(n('small','',ctx.period+tx(' 天比較')));
      const content=n('div','wd-content');
      if(!ctx.focus || (primary.has(key) && !['ready','lines','period'].includes(key) && !ctx.focus.values.length))empty(content);
      else builders[key](content,ctx,key);
      card.append(title,content);
      cards.push(card);
    }
    root.classList.add('wd-deck');
    root.replaceChildren(...cards);
  }
  window.DashboardWidgets={render,context,n,calendar};
})();
