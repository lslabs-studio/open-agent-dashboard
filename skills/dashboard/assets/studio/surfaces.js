/* Six whole-page compositions. All values come from the active dashboard context. */
(()=>{
  'use strict';
  const {tx}=window.BoardLocale;
  const {n}=window.DashboardWidgets;
  const {short,svg,spark,comparison}=window.DashboardPlots;
  const {chart,line,dates,block,btn,toggle,source,empty,fmt,value,delta}=window.DashboardEditions;
  const $=id=>document.getElementById(id);
  const finite=Number.isFinite;
  const icon=(key,size=16)=>window.DashboardViews.icon(key,size);
  const mark=(ctx,r)=>window.DashboardViews.mark(source(ctx,r)||r.m);
  const signed=v=>finite(v)?(v>0?'+':'')+fmt(v):'—';
  const span=(text,cls='')=>n('span',cls,text);
  const heading=text=>n('h2','',text);
  const compact=new Intl.NumberFormat('en',{notation:'compact',maximumFractionDigits:2});
  const rowName=r=>r?.m.label||tx('指標');
  const focusTrend=(r,pick)=>{
    pick(null,r.m.id);
    const panel=$('chart');
    panel.scrollIntoView({block:'center'});
    panel.focus({preventScroll:true});
  };
  function options(cls,title,items,current){
    const select=n('select',cls);
    select.setAttribute('aria-label',title);
    for(const [id,label] of items)select.add(new Option(label,id,false,id===current));
    return select;
  }
  function search(ctx,pick){
    const dialog=n('dialog','ds-find');
    dialog.setAttribute('aria-label',tx('搜尋指標與版面'));
    const input=n('input');
    input.type='search';
    input.placeholder=tx('搜尋指標或版面');
    input.setAttribute('aria-label',input.placeholder);
    const list=block('ds-results');
    const close=btn(tx('關閉搜尋'),'',()=>dialog.close(),icon('close'));
    const found=(text,key,run)=>btn(text,'',()=>{dialog.close();run()},key,text);
    function filter(){
      const items=[];
      const matches=name=>name.toLowerCase().includes(input.value.trim().toLowerCase());
      for(const r of ctx.rows){
        if(matches(r.m.label))items.push(found(r.m.label,mark(ctx,r),()=>pick(null,r.m.id)));
      }
      for(const b of $('views').querySelectorAll('[data-pick-view]')){
        if(matches(b.textContent+' '+b.dataset.reference)){
          items.push(found(b.textContent+' · '+b.dataset.reference,icon(b.dataset.pickView),()=>b.click()));
        }
      }
      list.replaceChildren(...items);
      if(!items.length)list.append(n('p','',tx('沒有符合的指標或版面。')));
    }
    input.oninput=filter;
    input.onkeydown=e=>{
      if(e.isComposing)return;
      if(e.key==='Enter')list.querySelector('button')?.click();
      if(e.key==='ArrowDown')list.querySelector('button')?.focus();
    };
    dialog.append(block('ds-row',icon('search'),input,close),list);
    dialog.onclose=()=>dialog.remove();
    document.body.append(dialog);
    filter();dialog.showModal();input.focus();
  }
  const phone=matchMedia('(max-width:560px)');
  function setup(){
    phone.addEventListener('change',()=>{if($('ds-search'))$('ds-search').hidden=phone.matches});
    document.addEventListener('keydown',e=>{
      if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'&&!document.querySelector('dialog[open]')){
        const trigger=$('ds-search');
        if(trigger){e.preventDefault();trigger.click()}
      }
    });
  }
  function reset(){
    $('ds-search')?.remove();
    $('ss-controls')?.remove();
    document.querySelector('.ds-find')?.remove();
  }
  let boardKey;
  function prepare(view,ctx,pick){
    const key=JSON.stringify([ctx.board.id,view]);
    if(key!==boardKey){
      reset();boardKey=key;
      filters={direction:'all',min:0};
      rankState={text:'',direction:'all',order:1,board:false};
      coverage=false;
    }
    if(view==='growth'||view==='journal'){
      const trigger=btn(tx('搜尋指標與版面'),'ds-search',()=>search(ctx,pick),icon('search',19),span(tx('搜尋指標或版面')),n('kbd','','Ctrl K'));
      trigger.id='ds-search';
      trigger.hidden=phone.matches;
      $('edition-nav').replaceChildren(trigger);
    }
  }
  function range(points){
    return points.length?short(points[0].day)+' – '+short(points.at(-1).day):tx('等待交件');
  }
  function bars(points,m,select,kind){
    const grid=block('ds-bars '+kind);
    const values=points.map(p=>p.value).filter(finite);
    const max=Math.max(0,...values),min=Math.min(0,...values);
    const height=max-min||1;
    const pct=v=>100*v/height+'%';
    grid.style.setProperty('--zero',pct(-min));
    for(const [i,p] of points.entries()){
      const label=p.day+' · '+(finite(p.value)?value(p.value,m):tx('缺報'));
      const b=btn(label,'ds-bar',()=>select(i),n('i'));
      b.disabled=!finite(p.value);
      if(!b.disabled){
        b.firstChild.style.height=pct(Math.abs(p.value));
        b.firstChild.style.bottom=pct(Math.min(0,p.value)-min);
      }
      grid.append(b);
    }
    return grid;
  }
  function dailyColumns(row,inspect){
    const card=block('ta-bars',block('ds-row',heading(tx('每日')+rowName(row)),span(range(row.points))));
    const values=row.values.map(p=>p.value);
    const top=Math.max(...values,0),low=Math.min(...values,0);
    const scale=block('ta-axis');
    for(let i=4;i>=0;i--)scale.append(span(compact.format(low+(top-low||1)*i/4)));
    const graph=bars(row.points,row.m,i=>inspect(i,false),'ta-graph');
    const bottom=block('ta-labels');
    const stride=Math.ceil(row.points.length/7);
    row.points.forEach((p,i)=>{
      if(i%stride===0)bottom.append(span(short(p.day)));
    });
    const highlight=i=>{
      for(const [j,b] of [...graph.children].entries())toggle(b,i===j);
      card.querySelector('.ds-row span').textContent=short(row.points[i].day)+'　'+value(row.points[i].value,row.m);
    };
    for(const [i,b] of [...graph.children].entries())b.onfocus=b.onpointerenter=()=>highlight(i);
    const peak=row.points.findIndex(p=>p.value===Math.max(...values));
    highlight(peak);
    graph.onpointerleave=()=>highlight(peak);
    card.append(block('ta-grid',scale,graph,bottom));
    return card;
  }
  function meter(row){
    const numbers=row.values.map(p=>p.value);
    const high=Math.max(...numbers);
    const pct=finite(row.last)&&row.last>=0&&high>0?row.last/high*100:null;
    const graph=svg('svg',{viewBox:'0 0 260 138','aria-hidden':true});
    const path={d:'M10 130a120 120 0 0 1 240 0',pathLength:100,fill:'none','stroke-width':12,'stroke-linecap':'round'};
    graph.append(svg('path',{...path,stroke:'var(--line)'}));
    if(pct>0)graph.append(svg('path',{...path,stroke:'var(--ta)','stroke-dasharray':pct+' 100'}));
    const meter=block('ta-meter',graph,n('b','',finite(pct)?fmt(pct)+'%':'—'));
    const footer=block('ta-foot');
    for(const [label,v] of [[tx('最低'),Math.min(...numbers)],[tx('最高'),high],[tx('最新'),row.last]]){
      footer.append(block('',span(label),n('strong','',value(v,row.m))));
    }
    const text=finite(pct)?tx('最新值比區間最高值低 ')+value(high-row.last,row.m):tx('僅比較有正值高峰的非負數據');
    return block('ta-target',block('ta-pane',heading(tx('最新值占高峰比例')),n('p','',rowName(row)+' · '+range(row.points)),meter,
      n('p','',pct===100?tx('最新值為區間最高值'):text)),footer);
  }
  // One day has no peak or trend yet. Say so instead of drawing a full gauge.
  function beginning(row){
    return block('ta-target',block('ta-pane',heading(tx('剛開始記錄')),n('p','',rowName(row)+' · '+range(row.points)),
      block('ta-meter ta-begin',n('b','',value(row.values[0].value,row.m))),
      n('p','',tx('每次更新會多一天的數字。從第二天起會畫出走勢。'))));
  }
  function growth(ctx,pick,inspect){
    const row=ctx.focus;
    if(!row?.values.length)return block('ta-none');
    return block('ta-overview',dailyColumns(row,inspect),row.values.length>1?meter(row):beginning(row));
  }
  function journal(ctx,pick,inspect){
    const row=ctx.focus;
    if(!row)return empty();
    const best=block('md-best',heading(tx('高峰日')));
    const peaks=[...row.values].sort((a,b)=>b.value-a.value).slice(0,5);
    const biggest=Math.max(1,...peaks.map(p=>Math.abs(p.value)));
    for(const p of peaks){
      const bar=n('i');
      bar.style.width=100*Math.abs(p.value)/biggest+'%';
      best.append(btn(p.day+' '+value(p.value,row.m),'',()=>inspect(row.points.indexOf(p),false),
        span(short(p.day)),block('',bar),span(value(p.value,row.m))));
    }
    if(!peaks.length)best.append(empty());
    const count=block('md-dots');
    const track=block('md-track',block('ds-row',heading(tx('每日紀錄')),span(row.values.length+' / '+row.points.length+tx(' 天'))),count);
    const average=row.values.reduce((s,p)=>s+p.value,0)/row.values.length;
    const legend=n('p','',tx('亮點為日均以上，空心為缺報'));
    for(const [i,p] of row.points.entries()){
      const b=btn(p.day+'　'+value(p.value,row.m),'md-dot',()=>inspect(i,false),n('i'));
      b.disabled=!finite(p.value);
      b.classList.toggle('high',finite(p.value)&&p.value>=average);
      b.onpointerenter=b.onfocus=()=>{legend.textContent=b.title};
      count.append(b);
    }
    if(count.children.length)track.append(legend);
    else track.append(empty());
    const balance=block('md-balance');
    for(const r of ctx.rows){
      const b=btn(r.m.label,'',()=>pick(null,r.m.id),n('b','',value(r.last,r.m)),span(r.m.label));
      toggle(b,r===row);balance.append(b);
    }
    return block('md-stats',best,track,block('md-totals',heading(tx('各指標最新值')),balance));
  }
  function heatmap(row,choose){
    const grid=block('cal-grid');
    for(const day of window.BoardLocale.weekdays)grid.append(n('small','',tx('週')+day));
    const numbers=row.values.map(p=>p.value);
    const min=Math.min(...numbers),max=Math.max(...numbers);
    row.points.forEach((p,i)=>{
      const text=value(p.value,row.m);
      const b=btn(p.day+' '+text,'cal-day',()=>choose(i),n('small','',i===0||p.day.endsWith('-01')?short(p.day):p.day.slice(-2)),n('b','',text));
      if(i===0)b.style.gridColumnStart=(new Date(p.day).getUTCDay()+6)%7+1;
      if(finite(p.value)){
        const ratio=max===min?.5:(p.value-min)/(max-min);
        b.style.setProperty('--intensity',15+85*ratio+'%');
        b.classList.toggle('hot',ratio>.55);
      }else b.classList.add('missing');
      grid.append(b);
    });
    return grid;
  }
  function calendar(ctx,pick){
    const row=ctx.focus;
    const tabs=block('sb-tabs');
    for(const r of ctx.rows){
      const b=btn(r.m.label,'',()=>pick(null,r.m.id));
      toggle(b,r===row);tabs.append(b);
    }
    if(!row?.values.length)return block('sb-home',tabs,empty());
    const selected=n('b','sb-active');
    const read=block('cal-readout');
    read.setAttribute('aria-live','polite');
    const title=span(tx('單日數值'));
    const plot=chart('sb',dates(row),[line(row,'var(--sb)')],row.m.label).node;
    const field=plot.querySelector('.ed-plot');
    const columns=bars(row.points,row.m,choose,'sb-bars');
    const grid=heatmap(row,choose);
    const high=row.values.reduce((a,b)=>a.value>b.value?a:b);
    function choose(i){
      const point=row.points[i];
      const text=finite(point.value)?value(point.value,row.m):tx('缺報');
      title.textContent=tx('單日數值 · ')+short(point.day);
      selected.textContent=text;
      read.replaceChildren(n('strong','',short(point.day)+'　'+text),span(tx('低')),n('i'),span(tx('高')));
      for(const [j,b] of [...grid.querySelectorAll('button')].entries()){
        toggle(b,i===j);toggle(columns.children[j],i===j);
      }
      field.showDate(i,false);
      field.querySelector('.ed-cursor').hidden=false;
    }
    const seek=()=>choose(Number(field.getAttribute('aria-valuenow')));
    field.onclick=seek;
    field.addEventListener('keydown',seek);
    field.onpointerleave=field.onblur=()=>choose([...columns.children].findIndex(b=>b.getAttribute('aria-pressed')==='true'));
    const labels=block('ds-row',span(short(row.points[0].day)),span(short(row.points.at(-1).day)));
    const peak=btn(tx('定位高峰日'),'sb-peak',()=>choose(row.points.indexOf(high)),span(tx('區間最高 · ')+short(high.day)),n('b','',value(high.value,row.m)));
    choose(row.points.length-1);
    return block('sb-home',tabs,block('sb-charts',block('sb-card',title,selected,plot),block('sb-card',peak,columns,labels)),
      block('sb-card',block('ds-row',heading(tx('每日分布')),read),grid));
  }
  // Twenty. Filtering does not alter which records the Agent requests.
  let rankState;
  const direction=v=>!finite(v)?'unavailable':v<0?'down':v>0?'up':'flat';
  const rate=r=>r.check.change_pct;
  const directions=[['all',tx('所有變化')],['up',tx('上升')],['down',tx('下降')],['flat',tx('持平')],['unavailable',tx('待比較')]];
  function rankRow(r,ctx,pick){
    const {m,check,points}=r;
    const roll=btn(tx('查看 ')+m.label,'rank-row',()=>focusTrend(r,pick));
    toggle(roll,r===ctx.focus);
    const title=block('tw-title',mark(ctx,r),n('strong','',m.label));
    const state=direction(rate(r));
    const percent=finite(rate(r))?signed(rate(r))+'%':tx('待比較');
    const change=block('tw-rate',span(percent,'tw-chip '+(check.good==='none'&&finite(rate(r))?'flat':check.good==='down'?{up:'down',down:'up'}[state]||state:state)));
    const graph=block('rank-spark');
    if(r.values.length)graph.append(spark(points,'#9555bf',116,29));
    const date=points.length?short(points.at(-1).day):tx('無紀錄');
    roll.replaceChildren(title,span(value(r.last,m),'tw-last'),change,span(value(check.previous,m),'tw-period'),
      span(value(check.current,m),'tw-period'),span(date,'tw-date'),graph);
    return roll;
  }
  function rank(ctx,pick){
    const search=n('input','tw-search');
    search.type='search';search.placeholder=tx('搜尋指標');
    search.setAttribute('aria-label',tx('搜尋指標'));
    search.value=rankState.text;
    const filter=options('tw-filter',tx('篩選變化'),directions,rankState.direction);
    const switchTo=board=>{rankState.board=board;refresh()};
    const listView=btn(tx('表格'),'tw-list',()=>switchTo(false),icon('rank'),tx('表格'));
    const cards=btn(tx('分組看板'),'tw-board',()=>switchTo(true),icon('gallery'),tx('分組看板'));
    const total=span('','tw-count');
    const top=block('tw-controls',listView,cards,total,filter,block('tw-input',icon('search'),search));
    const sort=btn(tx('依變化排序'),'sort-delta',()=>{rankState.order*=-1;refresh()});
    sort.id='sort-delta';
    const head=block('rank-head',block('tw-title',icon('metrics'),tx('指標名稱')),span(tx('最新值')),sort,span(tx('前期'),'tw-period'),
      span(tx('本期'),'tw-period'),span(tx('截止日'),'tw-date'),span(tx('趨勢'),'rank-spark'));
    const list=block('rank-list');
    const matches=r=>r.m.label.toLowerCase().includes(rankState.text.trim().toLowerCase())&&
      (rankState.direction==='all'||rankState.direction===direction(rate(r)));
    const compare=(a,b)=>finite(rate(a))&&finite(rate(b))?rankState.order*(rate(a)-rate(b)):Number(finite(rate(b)))-Number(finite(rate(a)));
    function refresh(){
      const rows=ctx.rows.filter(matches).sort(compare);
      total.textContent=rows.length+tx(' 筆');
      toggle(listView,!rankState.board);toggle(cards,rankState.board);
      list.replaceChildren();
      list.classList.toggle('tw-groups',rankState.board);
      sort.textContent=rankState.order>0?tx('變化率 ↑'):tx('變化率 ↓');
      head.hidden=rankState.board;
      if(!rows.length){list.append(n('p','ed-empty',tx('沒有符合條件的指標。')));return}
      if(!rankState.board){
        list.append(...rows.map(r=>rankRow(r,ctx,pick)));return;
      }
      for(const [label,group] of [[tx('下降'),'down'],[tx('持平或上升'),'up'],[tx('待比較'),'unavailable']]){
        const items=rows.filter(r=>group===direction(rate(r))||group==='up'&&rate(r)===0);
        const column=block('tw-group',block('tw-group-name',span(label,'tw-chip '+group),span(items.length)));
        column.append(...items.map(r=>rankRow(r,ctx,pick)));
        list.append(column);
      }
    }
    filter.onchange=()=>{rankState.direction=filter.value;refresh()};
    search.oninput=()=>{rankState.text=search.value;refresh()};
    refresh();
    const foot=ctx.period?tx('每期 ')+ctx.period+tx(' 天，依各指標的截止日比較。'):tx('各指標以來源提供的最新日期為準。');
    return block('tw-records',top,head,list,n('p','tw-note',foot));
  }
  // Superset. The paired dates refer to the two reporting periods, independent of chart zoom.
  let filters;
  const accepted=d=>(filters.direction==='all'||direction(d)===filters.direction)&&
    (!filters.min||finite(d)&&Math.abs(d)>=filters.min);
  function filterPanel(ctx,pick,refresh,limit){
    const panel=block('ss-side');
    panel.id='ss-controls';
    const which=options('ss-metric',tx('比較指標'),ctx.rows.map(r=>[r.m.id,r.m.label]),ctx.focus?.m.id);
    const kind=options('ss-direction',tx('變化方向'),directions.slice(0,4),filters.direction);
    const slide=n('input','ss-range');
    slide.type='range';slide.min=0;slide.max=Math.max(limit,1);
    slide.step='any';slide.value=filters.min;slide.setAttribute('aria-label',tx('最小差額'));
    const out=n('output','','');
    const read=()=>{out.textContent=fmt(+slide.value)};
    slide.oninput=read;read();
    function commit(){
      filters={direction:kind.value,min:+slide.value};
      refresh();
      if(document.body.classList.contains('rail-open'))$('scrim').click();
    }
    const clear=btn(tx('清除條件'),'ss-reset',()=>{kind.value='all';slide.value=0;read();commit()});
    which.onchange=()=>{
      filters={direction:'all',min:0};
      pick(null,which.value);
      if(document.body.classList.contains('rail-open'))$('scrim').click();
    };
    panel.append(block('ds-row',heading(tx('篩選器')),icon('changes')),span(tx('指標')),which,span(tx('變化方向')),kind,
      block('ds-row',span(tx('最小差額')),out),slide,block('ds-row',btn(tx('套用篩選'),'ss-apply',commit),clear));
    $('ss-controls')?.remove();
    $('rail').prepend(panel);
  }
  function ssPlot(items,row,inspect){
    const legend=block('ss-key',span(tx('本期')),span(tx('前期')));
    const title=block('ds-row',heading(tx('每日對照')),legend);
    const plot=block('ss-plot');
    const values=items.flatMap(p=>[p.now.value,p.before.value]).filter(finite);
    const max=Math.max(0,...values),min=Math.min(0,...values);
    const pct=v=>v*100/(max-min||1)+'%';
    const axis=block('ss-axis');
    for(let i=4;i>=0;i--)axis.append(span(compact.format(min+(max-min||1)*i/4)));
    for(const p of items){
      const label=[p.now,p.before].map(pt=>pt.day+' '+value(pt.value,row.m)).join(' / ');
      const pair=btn(label,'ss-pair',()=>inspect(p.i),'');
      for(const point of [p.now,p.before]){
        const column=n('i');
        if(finite(point.value)){
          column.style.height=pct(Math.abs(point.value));
          column.style.bottom=pct(Math.min(point.value,0)-min);
          column.className='observed';
        }
        pair.append(column);
      }
      pair.append(n('small','',short(p.now.day)));
      plot.append(pair);
    }
    return block('ss-pairs',title,block('ss-frame',axis,plot));
  }
  function ssTable(items,row,inspect){
    const unit=row.m.format==='percent'?tx('百分點'):row.m.unit||'';
    const table=block('ss-table',heading(tx('每日差額')+(unit?' · '+unit:'')));
    const max=Math.max(...items.map(p=>Math.abs(p.diff)),1);
    for(const p of items){
      const dates=short(p.now.day)+' / '+short(p.before.day);
      const label=finite(p.diff)?signed(p.diff):tx('缺報');
      const change=n('i',p.diff<0?'loss':'gain');
      change.style.width=50*Math.abs(p.diff||0)/max+'%';
      const day=btn(dates+tx(' 相差 ')+label,'delta-day',()=>inspect(p.i),span(dates),block('delta-track',change),n('b','',label));
      day.disabled=!finite(p.diff);
      table.append(day);
    }
    return table;
  }
  const rangePeriod=(a,b)=>short(a)+' – '+short(b);
  function ssInfo(items,row){
    const peak=items.filter(p=>finite(p.diff)).sort((a,b)=>Math.abs(b.diff)-Math.abs(a.diff))[0];
    const title=peak?short(peak.now.day)+tx(' 差距最大'):tx('資料不足');
    const body=peak?short(peak.now.day)+tx(' 相較 ')+short(peak.before.day)+tx('，差額為 ')+signed(peak.diff)+
      (row.m.format==='percent'?tx(' 個百分點'):window.BoardLocale.suffix(row.m.unit))+tx('。'):tx('所選日期沒有可比較的數字。');
    return block('ss-note',heading(title),n('p','',body),n('strong','',tx('比較期間')),
      n('p','',rangePeriod(row.check.start,row.check.end)+tx(' 對照 ')+rangePeriod(row.check.previous_start,row.check.previous_end)),
      n('p','',tx('篩選只影響逐日分析，兩期')+(row.check.aggregation||tx('統計'))+tx('保留完整區間。')));
  }
  function ssRing(items){
    const ring=block('ss-ring',n('strong','',items.length+tx(' 天')));
    const key=block('ss-legend');
    const fills=[];
    let cursor=0;
    for(const [name,id,color] of [[tx('上升'),'up','#24a6bc'],[tx('下降'),'down','#4d5286'],[tx('持平'),'flat','#65be94'],[tx('缺報'),'unavailable','#ff8843']]){
      const count=items.filter(p=>direction(p.diff)===id).length;
      if(!count)continue;
      const end=cursor+count/items.length*100;
      fills.push(color+' '+cursor+'% '+end+'%');
      cursor=end;
      const item=span(name+' '+count);
      item.style.setProperty('--key',color);
      key.append(item);
    }
    ring.style.background='conic-gradient('+fills.join(',')+')';
    return block('ss-mix',heading(tx('變化分布')),ring,key);
  }
  function changes(ctx,pick,inspect){
    const row=ctx.focus;
    const data=comparison(row?.m,row?.check);
    const items=(data?.now||[]).map((now,i)=>{
      const before=data.before[i];
      const diff=finite(now.value)&&finite(before.value)?now.value-before.value:null;
      return {now,before,diff,i};
    });
    const content=block('ss-grid');
    const filtered=span('');
    const choose=btn(tx('篩選器'),'ss-show',()=>{
      if(!$('open-rail').hidden)$('open-rail').click();
      else if(document.body.classList.contains('narrow'))$('toggle-sidebar').click();
      document.querySelector('.ss-metric').focus();
    },icon('changes'),tx('篩選'));
    const top=block('ss-tabs',icon('metrics'),span(rowName(row)+tx(' · 兩期比較')),filtered,choose);
    const stat=(label,number,points)=>block('ss-number',heading(label),n('b','',value(number,row.m)),spark(points,'#16849a',250,62));
    function refresh(){
      const visible=items.filter(p=>accepted(p.diff));
      filtered.textContent=visible.length+' / '+items.length+tx(' 天');
      if(!visible.length){
        const message=data?tx('沒有符合條件的日期，請調整篩選。'):tx('需要兩期的每日資料，收到後即可逐日對照。');
        content.replaceChildren(n('p','ss-none',message));return;
      }
      content.replaceChildren(stat(tx('本期')+window.BoardLocale.suffix(row.check.aggregation),row.check.current,data.now),
        stat(tx('前期')+window.BoardLocale.suffix(row.check.aggregation),row.check.previous,data.before),
        ssPlot(visible,row,inspect),ssInfo(visible,row),ssTable(visible,row,inspect),ssRing(visible));
    }
    filterPanel(ctx,pick,refresh,Math.max(...items.map(p=>Math.abs(p.diff)),0));
    refresh();
    return block('ss-workspace',top,content);
  }
  // Shadcn Dashboard. Each segmented gauge uses only the observations of its own metric.
  let coverage=false;
  function dial(parts,row){
    const total=parts.reduce((sum,item)=>sum+item.count,0);
    const ring=svg('svg',{viewBox:'0 0 220 220','aria-hidden':true});
    const legend=block('sd-legend');
    let offset=0;
    for(const [j,item] of parts.entries()){
      const pct=item.count/total*100;
      const swatch=n('i','sd-tone-'+j);
      legend.append(block('ds-row',swatch,span(item.name),n('b','',window.BoardLocale.plural(item.count,' 天')),span(fmt(pct)+'%')));
      const end=offset+pct;
      for(let i=Math.round(offset*.72);i<Math.round(end*.72);i++){
        ring.append(svg('path',{d:'M110 4v13',transform:'rotate('+i*5+' 110 110)',class:'sd-tone-'+j,stroke:'currentColor','stroke-width':3.4}));
      }
      offset=end;
    }
    const label=coverage?tx('已收到'):tx('最新值');
    const amount=coverage?fmt(row.values.length/row.points.length*100)+'%':value(row.last,row.m);
    const number=block('sd-center',icon(coverage?'calendar':'metrics',19),span(label),n('b','monitor-value',amount));
    return [block('sd-dial',ring,number),legend];
  }
  function monitor(ctx,row,pick){
    const tile=btn(tx('查看 ')+row.m.label,'monitor-tile',()=>focusTrend(row,pick));
    const top=block('monitor-title',icon('pulse'),row.m.label,icon('next'));
    tile.replaceChildren(top);
    toggle(tile,row===ctx.focus);
    if(row.values.length){
      const parts=coverage?[{name:tx('已收到'),count:row.values.length},{name:tx('缺報'),count:row.points.length-row.values.length}]:
        window.DashboardEditions.movements([row]);
      tile.append(...dial(parts,row));
      tile.append(block('sd-foot',span(range(row.points)),delta(row.check.change_pct,row.check.good)));
    }else{
      const role=ctx.board.automation?.roles?.find(r=>r.source_id===row.m.source_id);
      tile.append(n('p','ed-empty',role?.status||row.check.reason||tx('等待資料')));
    }
    return tile;
  }
  function wall(ctx,pick){
    const root=block('wallboard');
    const modes=block('sd-modes');
    function refresh(){
      for(const [i,b] of [...modes.children].entries())toggle(b,coverage===Boolean(i));
      root.replaceChildren(...ctx.rows.map(r=>monitor(ctx,r,pick)));
      if(!ctx.rows.length)root.append(empty());
    }
    for(const label of [tx('每日變化'),tx('資料完整度')]){
      modes.append(btn(label,'sd-kind',()=>{coverage=label===tx('資料完整度');refresh()}));
    }
    refresh();
    return block('sd-wall',modes,root);
  }
  window.DashboardSurfaces={setup,prepare,reset,growth,journal,calendar,rank,changes,wall};
})();
