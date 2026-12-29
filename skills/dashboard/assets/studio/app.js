(() => {
  'use strict';
  const {tx}=window.BoardLocale;
  const $ = id => document.getElementById(id);
  const preview = window.OPEN_AGENT_DASHBOARD_PREVIEW;
  const offline = Boolean(preview) || location.protocol === 'file:';
  const {svg,spark,short,draw,comparison}=window.DashboardPlots;
  const views=window.DashboardViews;
  const verdicts = new Map([
    ['alert',tx('達提醒門檻')],['missing',tx('資料不完整')],['stale',tx('資料過期')],
    ['unavailable',tx('無法判讀')],['no_baseline',tx('缺比較基準')],['ok',tx('已比較')]
  ]);
  const stateLabels = new Map([
    ['ok',tx('已同步')],['error',tx('更新失敗')],['stale',tx('資料過期')],
    ['pending',tx('等待資料')],['auth_required',tx('尚待授權')]
  ]);
  const connections = new Map([
    ['agent_mail',tx('Gmail 授權交辦')],['grok',tx('Grok Bot 原生排程收件')],
    ['native',tx('內建唯讀連線')],['waiting',tx('待綁定')],['sample',tx('離線模擬')],['shared',tx('沿用已驗證的資料')],
    ['local',tx('本機 Agent')],['csv',tx('本機 CSV')],['inbox',tx('由來源回報')],
    ['perplexity','Perplexity Computer'],['hermes','Hermes Agent'],
    ['github_report',tx('GitHub 報表')],['github','GitHub'],['ga4','Google Analytics 4'],
    ['gsc','Google Search Console']
  ]);
  const icons = new Map(Object.entries({
    reload: 'M20 11a8 8 0 1 0-2 6M20 5v6h-6',
    clicks: 'm4 3 6 17 2.4-7.6L20 10 4 3Zm9.5 10.5 6 6',
    impressions:'M2 12s4-7 10-7 10 7 10 7-4 7-10 7-10-7-10-7Zm13 0a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
    users:'M16 20v-1.5a5 5 0 0 0-5-5H8a5 5 0 0 0-5 5V20M13 7a3.5 3.5 0 1 1-7 0 3.5 3.5 0 1 1 7 0Zm4-3a3.5 3.5 0 0 1 0 6.5M18 14a5 5 0 0 1 3 4.5V20',
    views:'M5 3h14a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2ZM3 9h18M7 6h.1M10 6h.1',
    line:'M3 4v16h18M6 15l5-6 4 3 6-7',
    table:'M4 4h16v16H4ZM4 9h16M4 14h16M10 9v11',
    caret:'m6 9 6 6 6-6',
    up:'m5 18 14-13M8 5h11v11',
    down:'m5 6 14 13M8 19h11V8',
    search:'M16 10a6.5 6.5 0 1 1-13 0 6.5 6.5 0 1 1 13 0Zm-1.5 5L21 21',
    bars:'M5 20v-5m7 5V9m7 11V4',
    data:'M4 6a8 3 0 0 0 16 0 8 3 0 0 0-16 0Zm0 0v12a8 3 0 0 0 16 0V6M4 12a8 3 0 0 0 16 0'
  }));
  function el(tag, text, cls) {
    const node = document.createElement(tag);
    if (text != null) node.textContent = text;
    if (cls) node.className = cls;
    return node;
  }
  function icon(key, size=18, cls='') {
    const node = svg('svg',{width:size,height:size,class:cls,viewBox:'0 0 24 24','aria-hidden':'true'});
    node.append(svg('path',{d:icons.get(key)||icons.get('line'),stroke:'currentColor','stroke-width':1.9,'stroke-linecap':'round','stroke-linejoin':'round',fill:'none'}));
    return node;
  }
  let board, active, days=28, mode='line', loading=false, lastData='';
  function format(v,m,withUnit=false) {
    if (!Number.isFinite(v)) return tx('無資料');
    if(m.currency)return window.BoardLocale.value(v,m);
    const unit=m.format==='percent'?'%':(withUnit && m.unit?' '+m.unit:'');
    return v.toLocaleString(window.BoardLocale.lang,Math.abs(v)<1&&v?{maximumSignificantDigits:4}:{maximumFractionDigits:m.format==='number'?0:2})+unit;
  }
  function time(value,full=false) {
    if (value==null || !Number.isFinite(Date.parse(value))) return tx('尚無紀錄');
    const opts={month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23',timeZone:board.timezone||'UTC'};
    if(full) opts.year='numeric';
    try { return new Intl.DateTimeFormat(window.BoardLocale.lang,opts).format(new Date(value)); }
    catch {return new Date(value).toISOString().slice(0,16)+' UTC'}
  }
  const range=metric=>window.DashboardWidgets.calendar(metric,days);
  function change(points,m) {
    const now=points.at(-1)?.value, prev=points.at(-2)?.value;
    const diff=el('span',null,'change');
    if(prev==null) diff.textContent=tx('無前日資料');
    else if(prev===now) diff.textContent=tx('與前日持平');
    else {
      const amount=m.format==='percent'||prev===0?Math.abs(now-prev):Math.abs((now-prev)/prev*100);
      const unit=m.format==='percent'?tx(' 百分點'):prev===0?'':'%';
      const label=amount<0.01?'<0.01':amount.toLocaleString(window.BoardLocale.lang,{maximumFractionDigits:2});
      diff.classList.add(now>prev?'up':'down');
      diff.append(icon(now>prev?'up':'down',13),label+unit,el('small',tx('較前日')));
      diff.setAttribute('aria-label',(now>prev?tx('較前日增加'):tx('較前日減少'))+label+unit);
      diff.title=tx('前一天 ')+format(prev,m,true);
    }
    return diff;
  }
  function checkFor(metric) {
    return board.insights?.checks?.find(check=>check.metric_id===metric.id);
  }
  // Sources read by this service answer within seconds. Agents may take hours.
  function reading(source){
    return board.automation?.roles?.find(r=>r.source_id===source.id)?.driver==='native';
  }
  function metricState(m) {
    const source=board.sources.find(s=>s.id===m.source_id);
    const check=checkFor(m);
    if(source?.status==='auth_required')return tx('待授權');
    if(source?.status==='error')return tx('同步失敗');
    if(source?.status==='paused')return tx('已暫停');
    if(source?.status==='pending'&&!source.last_success)return reading(source)?tx('正在讀取'):tx('等候首次交件');
    if(check?.status==='no_baseline'&&check.previous===null)return tx('記錄中');
    if(check&&check.status!=='ok')return verdicts.get(check.status);
    if(source?.status==='stale')return tx('資料過期');
    return '';
  }
  function renderBrief() {
    const a=board.automation, insights=board.insights;
    $('automation').hidden=!a;
    $('automation').replaceChildren();
    $('delivery').hidden=!a?.delivery;
    $('delivery').textContent=a?.delivery||'';
    const notices=(a?.warnings||board.warnings||[]).filter(message=>!board.demo||message!==tx('全部資料與 Agent 均為離線模擬。'));
    $('demo').textContent=tx('資料與 Agent 均為模擬');
    $('warnings').replaceChildren(...notices.map(message=>el('p',message,'warning')));
    if(a){
      const status=a.paused?tx('已暫停'):a.state;
      $('automation').append(el('strong',status));
      if(a.next_run&&!a.paused){
        const label=board.demo?tx('模擬排程'):offline?tx('快照預定時間'):tx('下次更新');
        $('automation').append(el('span',`${label} ${time(a.next_run)}`));
      }
    }
    $('brief').hidden=!insights?.headline;
    if(!insights?.headline)return;
    $('brief').classList.toggle('alert',insights.alert_count>0);
    $('brief').classList.toggle('unknown',!insights.alert_count&&!insights.checks?.some(c=>Number.isFinite(c.change_pct)));
    $('headline').textContent=insights.headline;
    $('rule').replaceChildren();
    if(insights.window_days)$('rule').append(el('strong',tx`比較前後兩期，各 ${insights.window_days} 天`));
    if(Number.isFinite(insights.drop_pct)){
      $('rule').append(el('span',tx`跌幅門檻 ${insights.drop_pct}%`));
    }
  }
  function comparisonValue(name,value,d1,d2,check){
    const cell=el('div');
    const unit=check.unit&&check.unit!=='%'?` ${check.unit}`:check.unit||'';
    const text=Number.isFinite(value)?value.toLocaleString(window.BoardLocale.lang,Math.abs(value)<1&&value?{maximumSignificantDigits:4}:{maximumFractionDigits:2})+unit:tx('無資料');
    cell.append(el('span',name),el('strong',text));
    if(d1&&d2)cell.append(el('small',d1===d2?short(d1):tx`${short(d1)} 至 ${short(d2)}`));
    const base=Math.max(check.previous,check.current);
    if(check.previous>=0&&check.current>=0&&Number.isFinite(base)&&base>0&&Number.isFinite(value)){
      const bar=el('i',null,'total-bar');
      bar.style.setProperty('--amount',100*value/base+'%');
      cell.append(bar);
    }
    return cell;
  }
  function dayLink(metric,check){
    const data=comparison(metric,check);
    if(!data||!Number.isFinite(check.change_pct))return null;
    const diffs=data.now.map(({value},i)=>{
      const ref=data.before[i].value;
      return Number.isFinite(value)&&Number.isFinite(ref)?value-ref:0;
    });
    const change=check.change_pct<0?Math.min(...diffs):Math.max(...diffs);
    if(!change||change*check.change_pct<0)return null;
    const idx=diffs.indexOf(change);
    const label=short(data.now[idx].day)+tx(' 較 ')+short(data.before[idx].day);
    const unit=metric.format==='percent'?tx(' 個百分點'):window.BoardLocale.suffix(metric.unit);
    const amount=Math.abs(change).toLocaleString(window.BoardLocale.lang,{maximumFractionDigits:3});
    const b=el('button',label+(change<0?tx(' 少 '):tx(' 多 '))+amount+unit,'day-link');
    b.type='button';
    b.title=tx('查看兩期單日差距最大的')+(change<0?tx('下滑'):tx('上升'));
    b.append(views.icon('compare',16));
    b.onclick=()=>inspectDay(idx);
    return b;
  }
  function inspectDay(idx,compare=true){
    mode=compare?'compare':'line';
    renderChart();
    const plot=$('chart').querySelector('.plot');
    plot?.focus({preventScroll:true});
    plot?.dispatchEvent(new CustomEvent('inspectday',{detail:idx}));
    $('chart').scrollIntoView({block:'center'});
  }
  function renderEvidence(metric){
    const block=$('evidence'),check=metric&&checkFor(metric);
    block.replaceChildren();
    block.hidden=!check;
    const summary=board.insights?.summary||'';
    $('summary').textContent=check?.action&&summary.endsWith(check.action)?summary.slice(0,-check.action.length):summary;
    if(!check)return;
    block.dataset.status=check.status;
    const title=el('div',null,'basis');
    const span=board.insights.window_days;
    const comparisonTitle=span?span+tx(' 天比較'):tx('本期')+tx('比較');
    title.append(el('h3',metric.label+' · '+comparisonTitle));
    title.append(el('span',[check.aggregation,check.timezone].filter(Boolean).join(' · ')));
    block.append(title);
    if(Number.isFinite(check.current)||Number.isFinite(check.previous)){
      const row=el('div',null,'comparison');
      row.append(comparisonValue(tx('前期'),check.previous,check.previous_start,check.previous_end,check));
      row.append(comparisonValue(tx('本期'),check.current,check.start,check.end,check));
      const delta=el('div');
      delta.append(el('span',tx('變化')));
      const pct=check.change_pct;
      if(Number.isFinite(pct)){
        const value=pct.toLocaleString(window.BoardLocale.lang,{maximumFractionDigits:2,signDisplay:'exceptZero'});
        delta.append(el('strong',`${value}%`,check.status==='alert'?'problem':''));
      }else delta.append(el('strong',tx('不比較'),'no-comparison'));
      row.append(delta);
      block.append(row);
      const inspect=dayLink(metric,check);
      if(inspect)block.append(inspect);
    }
    if(check.reason&&!Number.isFinite(check.change_pct))block.append(el('p',check.reason,'reason'));
    if(check.missing_days?.length&&check.status!=='no_baseline'){
      const dates=check.missing_days.slice(0,5).join('、');
      block.append(el('p',tx('缺少 ')+dates+(check.missing_days.length>5?tx(' 等日期'):''),'reason'));
    }
    if(check.action)block.append(el('p',check.action,'next-step'));
  }
  function renderMetrics() {
    const fragment=document.createDocumentFragment();
    for(const m of board.metrics) {
      const points=range(m);
      const latest=points.at(-1);
      const k=el('button',null,'kpi');
      k.type='button';
      k.setAttribute('aria-controls','chart evidence');
      k.setAttribute('aria-pressed',String(m.id===active));
      const head=el('span',null,'k-head');
      const title=el('span');
      const src=board.sources.find(s=>s.id===m.source_id);
      const source=board.automation?.roles?.find(r=>r.source_id===m.source_id)||src||m;
      k.dataset.channel=views.channel(source);
      title.append(views.mark(source),m.label);
      head.append(title,el('small',latest?short(latest.day):''));
      const foot=el('span',null,'k-foot');
      if(Number.isFinite(latest?.value))foot.append(change(points,m),spark(points,'var(--series)'));
      else foot.textContent=board.sources.find(s=>s.id===m.source_id)?.label||'';
      const n=el('span',format(latest?.value,m),'number');
      if(!Number.isFinite(latest?.value))n.classList.add('no-value');
      n.title=tx('最新值 ')+format(latest?.value,m,true);
      const info=el('span',null,'k-value');
      info.append(n);
      const status=metricState(m);
      if(status)info.append(el('span',status,checkFor(m)?.status==='alert'?'problem':'warning'));
      k.append(head,info,foot);
      k.onclick=()=>selectMetric(null,m.id);
      fragment.append(k);
    }
    $('metrics').replaceChildren(fragment);
    $('metrics').hidden=!board.metrics.length;
  }
  function selectMetric(source,id){
    if(id){
      active=id;
      for(const [i,item] of Array.from($('metrics').children).entries()){
        item.setAttribute('aria-pressed',String(board.metrics[i].id===active));
      }
      renderLayout();
      renderChart();
    }
    if(source){
      window.DashboardEditions.reveal($('collaboration'));
      for(const item of $('sources').querySelectorAll('details'))item.open=item.dataset.id===String(source);
      $('collaboration').scrollIntoView({block:'nearest'});
      $('sources').querySelector('details[open] summary')?.focus({preventScroll:true});
    }
  }
  function chartControls(metric,compare){
    $('chart-tools').hidden=!metric?.points?.length;
    $('compare-toggle').hidden=!compare;
    for(const key of ['line','bar','compare','table']){
      const control=$(key+'-toggle');
      control.setAttribute('aria-pressed',String(mode===key));
    }
  }
  function displayHero(metric,points,check){
    const hero=$('hero-value');
    hero.replaceChildren();
    if(!metric)return;
    if(Number.isFinite(check?.current)){
      const span=board.insights?.window_days;
      const label=el('span',check.point_label||(span?tx('本期 ')+span+tx(' 天')+window.BoardLocale.suffix(check.aggregation):check.aggregation));
      const value=el('b',window.BoardLocale.value(check.current,metric));
      hero.append(value);
      if(Number.isFinite(check.change_pct)){
        const pct=check.change_pct;
        const badge=el('span',pct.toLocaleString(window.BoardLocale.lang,{signDisplay:'exceptZero',maximumFractionDigits:2})+'%',check.good==='none'?'':(check.good==='down'?pct>0:pct<0)?'decline':'rise');
        badge.title=tx('相較前一期');
        hero.append(badge);
      }
      hero.append(label);
    }else if(points.length){
      hero.append(el('b',format(points.at(-1).value,metric)),el('span',tx('最近紀錄 · ')+short(points.at(-1).day)));
    }
  }
  function renderTable(panel,points,metric){
    const list=el('div',null,'list'),t=el('table'),hd=el('thead'),tr=el('tr'),body=el('tbody');
    tr.append(el('th',tx('資料日期')),el('th',metric.label));hd.append(tr);
    for(const p of points.slice().reverse()){
      const row=el('tr');
      row.append(el('td',p.day),el('td',p.value==null?tx('缺少資料'):format(p.value,metric,true)));
      body.append(row);
    }
    t.append(hd,body);list.append(t);panel.append(list);
  }
  function authHint(){
    if(board.setup)return tx('連結資料來源後，數字會顯示在這裡。');
    return board.automation?tx('請從這台電腦開啟首頁，在「我的看板」選擇繼續設定。'):tx('請在對話中索取授權連結。');
  }
  // Only a browser allowed to manage this board receives board.setup from the service.
  function setupLink(label,step){
    const link=el('a',label,'tool main-action setup-link');
    link.href=board.setup+(step?'?step='+encodeURIComponent(step):'');
    return link;
  }
  // Only the owner's browser receives a setup address.
  function renderSettings(){
    document.querySelectorAll('.board-settings').forEach(link=>link.remove());
    if(!board.setup)return;
    const entry=(css,...content)=>{
      const link=el('a',null,css+' board-settings');
      link.href=board.setup;
      link.append(...content,el('span',tx('看板設定')));
      return link;
    };
    $('new-board')?.before(entry('nav-link',views.icon('settings')));
    // Some layouts have no sidebar. Every layout has this footer.
    $('zone').before(entry('foot-link'));
  }
  function renderResume(){
    renderSettings();
    const box=$('resume');
    const everyone=board.automation?.roles||[];
    const isPublic=role=>['github','npm','pypi','wikipedia'].includes(role.kind);
    const roles=everyone.filter(r=>!isPublic(r));
    const missing=roles.filter(r=>!r.bound);
    const failed=everyone.filter(r=>r.bound&&board.sources.some(s=>s.id===r.source_id&&s.status==='error'));
    box.hidden=offline||board.demo||!(missing.length||failed.length);
    box.classList.toggle('failed',failed.length>0);
    if(box.hidden)return box.replaceChildren();
    const text=el('div');
    if(failed.length){
      const empty=failed.every(r=>!r.latest_day);
      text.append(el('strong',failed.length===1?tx('來源沒有更新成功'):tx`${failed.length} 個來源沒有更新成功`),
        el('span',failed.map(r=>r.label).join('、')+(empty?tx(' 還沒有數字。'):tx(' 顯示的是上次收到的數字。'))));
      if(failed.every(isPublic)){
        const why=new Set(failed.map(r=>board.sources.find(s=>s.id===r.source_id).last_error).filter(Boolean));
        text.append(...[...why].map(reason=>el('span',reason)));
        return box.replaceChildren(text,el('span',tx('稍後會自動再試。'),'hint'));
      }
      failed.sort((a,b)=>isPublic(a)-isPublic(b));
      return box.replaceChildren(text,board.setup?setupLink(tx('檢查連線'),failed[0].source_id):el('span',authHint(),'hint'));
    }
    text.append(el('strong',tx`已連結 ${roles.length-missing.length} / ${roles.length} 個資料來源`),
      el('span',missing.map(r=>r.label).join('、')+tx(' 還沒有數字。')));
    box.replaceChildren(text,board.setup?setupLink(tx('繼續設定')):el('span',authHint(),'hint'));
  }
  function pendingSource(source,metric){
    const box=el('div',null,'empty waiting');
    const needsAuth=source?.status==='auth_required';
    const first=source?.status==='pending'&&!source.last_success&&reading(source);
    const action=needsAuth?authHint():first?tx('第一次讀取通常需要幾秒。'):tx('收到每日數值後，這裡會顯示趨勢。');
    const title=metricState(metric)||tx('等候首次交件');
    box.append(views.icon(needsAuth?'locked':'clock',29),el('strong',title),el('span',action));
    if(source&&needsAuth&&board.setup){
      box.append(setupLink(tx('連結資料'),source.id));
    }else if(source&&!first){
      const inspect=el('button',tx('查看來源狀態'),'open-source');
      inspect.type='button';
      inspect.onclick=()=>selectMetric(source.id);
      box.append(inspect);
    }
    return box;
  }
  let printing=false;
  function renderChart(){
    const metric=board.metrics.find(m=>m.id===active);
    renderEvidence(metric);
    const panel=$('chart'),check=metric&&checkFor(metric);
    const compare=comparison(metric,check);
    if(mode==='compare'&&!compare)mode='line';
    chartControls(metric,compare);
    panel.replaceChildren();
    $('caption').replaceChildren();
    const current=mode==='compare'?compare.now:metric?range(metric):[];
    displayHero(metric,current,check);
    if(!metric){
      $('metric-title').textContent=tx('指標趨勢');$('period').textContent='';
      panel.append(el('div',tx('請透過代理加入要追蹤的指標。'),'empty'));return;
    }
    $('metric-title').textContent=metric.label+' · '+tx('趨勢')+(metric.unit?' · '+metric.unit:'');
    $('period').textContent=current.length?current[0].day+tx(' 至 ')+current.at(-1).day:'';
    const source=board.sources.find(s=>s.id===metric.source_id);
    const previous=mode==='compare'?compare.before:null;
    const missing=current.filter(p=>p.value==null).length;
    if(previous){
      $('caption').append(tx('本期 ')+short(current[0].day)+' – '+short(current.at(-1).day),
        el('span',tx('前期 ')+short(previous[0].day)+' – '+short(previous.at(-1).day),'compare-key'));
    }else{
      $('caption').append(source?.label||metric.label);
      if(current.length)$('caption').append(el('span',missing?tx('缺少 ')+missing+tx(' 天，未補零'):tx('共 ')+current.length+tx(' 筆日資料'),'gap'));
    }
    if(!current.length){
      panel.append(pendingSource(source,metric));
    }else if(mode==='table')renderTable(panel,current,metric);
    else if(!draw(panel,{points:current,previous,metric,mode,printing,format:v=>v==null?tx('缺少資料'):format(v,metric,true)})){
      panel.append(el('div',tx('還沒有可繪製的數值'),'empty'));
    }
  }
  function field(label,value){
    const row=el('div',null,'split');row.append(el('span',label),el('span',value));return row;
  }
  function scheduleDetails(meta,s,role){
    const schedule=board.automation;
    const minutes=s.interval_minutes;
    if(schedule?.daily_at){
      const freq=schedule.weekday==null?tx('每天'):tx('每週')+window.BoardLocale.weekdays[schedule.weekday];
      meta.append(field(tx('預定時間'),`${freq} ${schedule.daily_at}`));
    }else if(s.daily_at)meta.append(field(tx('更新時間'),tx`每天 ${s.daily_at}`));
    else if(minutes&&!role){
      const freq=minutes%1440===0?tx`每 ${minutes/1440} 天`:minutes%60===0?tx`每 ${minutes/60} 小時`:tx`每 ${minutes} 分鐘`;
      meta.append(field(s.provider==='inbox'?tx('預期交付'):tx('更新頻率'),freq));
    }
    if(!board.demo&&!schedule?.paused&&s.next_run){
      const inbox=(role?.driver||s.provider)==='inbox';
      meta.append(field(inbox?tx('下次預期交件'):tx('下次排程'),time(s.next_run)));
    }
  }
  function sourceDetails(s,role){
    const meta=el('div',null,'detail');
    if(role?.reason)meta.append(el('p',role.reason,'assignment'));
    if(Number.isInteger(role?.cycles))meta.append(field(tx('連續自動更新'),tx`${role.cycles} 期`));
    if(s.target)meta.append(field(tx('資料對象'),s.target));
    const driver=role?.driver||s.provider;
    meta.append(field(tx('連接方式'),connections.get(driver)||driver));
    if(s.expected_day)meta.append(field(tx('應有資料日'),s.expected_day));
    meta.append(field(tx('上次成功'),time(s.last_success)));
    scheduleDetails(meta,s,role);
    if(s.status==='auth_required')meta.append(el('p',authHint(),'assignment'));
    if(s.last_error)meta.append(el('p',s.last_error,'err'));
    return meta;
  }
  function coverage(label,s){
    const metrics=board.metrics.filter(m=>m.source_id===s.id);
    const data=metrics.map(range);
    const scores=new Map();
    for(const series of data){
      for(const p of series){
        const known=scores.get(p.day)||0;
        scores.set(p.day,known+Number(Number.isFinite(p.value)));
      }
    }
    const daysShown=[...scores.keys()].sort().slice(-days);
    if(!daysShown.length)return;
    const row=el('span',null,'coverage');
    const full=daysShown.filter(d=>scores.get(d)===metrics.length).length;
    const title=tx('各指標均有數值的日期 ')+full+' / '+daysShown.length+tx(' 天');
    row.title=title;
    row.setAttribute('role','img');
    row.setAttribute('aria-label',title);
    for(const day of daysShown){
      const cell=el('i',null,scores.get(day)===metrics.length?'complete':'partial');
      cell.title=day+' · '+scores.get(day)+' / '+metrics.length+tx(' 個指標');
      row.append(cell);
    }
    label.append(row);
  }
  function renderSources(){
    const area=$('sources');
    const open=new Set([...area.querySelectorAll('details[open]')].map(n=>n.dataset.id));
    const ok=board.sources.filter(s=>s.status==='ok').length;
    const a=board.automation;
    $('source-heading').textContent=a?tx('協作分工'):tx('資料來源');
    $('counts').textContent=a?tx`已就緒 ${a.ready} / ${a.total}`:tx`${ok} / ${board.sources.length} 正常`;
    area.replaceChildren();
    if(!board.sources.length)area.append(el('p',tx('尚未加入來源')));
    for(const s of board.sources){
      const src=el('details');src.dataset.id=s.id;src.open=open.has(String(s.id));
      const summary=el('summary');
      const label=el('span',null,'text');
      const role=a?.roles?.find(r=>r.source_id===s.id);
      const cls=s.status==='ok'?'':s.status==='error'?'problem':'warning';
      const state=role?.status||stateLabels.get(s.status)||tx('未確認');
      const owner=role?.agent;
      const name=role?.label||s.label;
      label.append(el('strong',name));
      if(owner&&owner!==name&&owner!==name+tx('（模擬）'))label.append(el('span',owner,'owner'));
      label.append(el('span',state,'state '+cls));
      coverage(label,s);
      summary.append(views.mark(role||s),label,icon('caret',17,'caret'));
      src.append(summary,sourceDetails(s,role));
      area.append(src);
    }
  }
  function renderLayout(){
    window.DashboardStudio?.update(board,active,days);
  }
  // Two sources can report the same metric. Say which one each number belongs to.
  function nameApart(metrics,sources){
    const same=label=>metrics.filter(m=>m.label===label).length>1;
    const shared=new Set(metrics.map(m=>m.label).filter(same));
    for(const m of metrics.filter(m=>shared.has(m.label))){
      const source=sources.find(s=>s.id===m.source_id)?.label;
      if(source)m.label=source+' · '+m.label;
    }
  }
  function render(data) {
    const previous=board;
    board=window.BoardLocale.sample(data);
    nameApart(board.metrics,board.sources);
    if(previous?.id!==data.id || !board.metrics.some(m=>m.id===active)){
      const visible=new Set(board.metrics.map(m=>m.id));
      const valid=(board.insights?.checks||[]).filter(c=>visible.has(c.metric_id)&&Number.isFinite(c.change_pct));
      const alerts=valid.filter(c=>c.status==='alert');
      const top=(alerts.length?alerts:valid).sort((a,b)=>Math.abs(b.change_pct)-Math.abs(a.change_pct))[0];
      active=top?.metric_id||(board.metrics.find(m=>m.points?.length)||board.metrics[0])?.id;
      mode='line';
    }
    document.title=board.title+' · OpenAgent Dashboard';
    $('name').textContent=board.title;
    $('demo').hidden=!board.demo;
    $('goal').textContent=board.goal||'';
    $('updated').textContent=(offline?tx('快照更新時間　'):tx('看板更新時間　'))+time(board.updated_at,true);
    $('zone').textContent=board.timezone||'UTC';
    $('content').hidden=false;
    renderResume();renderBrief();renderMetrics();renderSources();renderLayout();renderChart();
  }
  async function get(url){
    const response=await fetch(url,{cache:'no-store',signal:AbortSignal.timeout(15000)});
    if(!response.ok)throw response;
    return response.json();
  }
  let route=null;
  if(!offline&&location.pathname.startsWith('/b/')){
    try{route=decodeURIComponent(location.pathname.split('/')[2])}catch{route=null}
  }
  let refreshTimer;
  function scheduleRead(failed){
    if(offline)return;
    clearTimeout(refreshTimer);
    const waiting=board?.sources.filter(s=>!s.last_success)||[];
    const pause=waiting.some(s=>s.status==='pending')?1000:waiting.some(s=>s.status==='error')?5000:30000;
    // Nothing is on screen yet, so do not leave an empty page until the next regular read.
    refreshTimer=setTimeout(refresh,failed&&!lastData?2000:pause);
  }
  function hideBoard(){
    window.DashboardStudio?.clear();
    views.clear();
    board=null;
    $('resume').hidden=true;
    $('content').hidden=true;
    $('picker').hidden=true;
    $('notice').hidden=false;
    lastData='';
  }
  async function refresh(){
    if(loading)return;
    let failed=false;
    loading=true;
    $('reload').disabled=true;
    try {
      const available=offline?preview?.boards||[]:(await get('/api/boards')).boards;
      if(!available.length){
        hideBoard();
        $('notice').textContent=tx('目前沒有看板。告訴已連線的 Agent 你想追蹤的指標，建立後即可在這裡查看。');
        return;
      }
      $('boards').replaceChildren(...available.map(item=>new Option(item.demo?tx(item.title):item.title,item.id)));
      $('picker').hidden=available.length<2;
      const id=route||available[0].id;
      $('boards').value=id;
      const data=offline?available.find(b=>b.id===id):await get('/api/boards/'+encodeURIComponent(id));
      if(!data) throw Error();
      const encoded=JSON.stringify(data);
      if(encoded!==lastData){render(data);lastData=encoded}
      $('notice').hidden=true;$('mode').textContent=offline?preview?.mode||tx('離線預覽'):tx('已連線');
      $('mode').className=offline?'':'live';
    }catch(error){
      if(error.status===401||error.status===403||error.status===404){
        hideBoard();
        const missing=error.status===404;
        $('mode').className='';$('mode').textContent=missing?tx('找不到看板'):tx('待授權');
        $('notice').textContent=missing?tx('這個看板已不存在，請確認網址。'):tx('檢視授權已失效。請回首頁重新開啟看板。');
        return;
      }
      failed=true;
      $('mode').className='';$('mode').textContent=tx('連線中斷');
      $('notice').hidden=false;
      $('notice').textContent=lastData?tx('無法重新讀取，以下保留上次成功的畫面。'):tx('無法讀取看板，請確認網址及服務狀態。');
    }finally{
      loading=false;$('reload').disabled=false;
      scheduleRead(failed);
    }
  }
  $('boards').onchange=e=>{
    if(offline){route=e.target.value;refresh()}
    else location.href='/b/'+encodeURIComponent(e.target.value);
  };
  $('reload').replaceChildren(icon('reload',16),el('span',tx('更新畫面')));
  $('reload').title=tx('重新讀取已儲存的資料');$('reload').setAttribute('aria-label',tx('重新讀取已儲存的資料'));
  $('reload').hidden=offline;$('reload').onclick=refresh;
  views.bind();
  for(const key of ['line','bar','table','compare']){
    const control=$(key+'-toggle');
    const symbol=key==='bar'?'bars':key;
    control.replaceChildren(key==='compare'?views.icon('compare',16):icon(symbol,16));
    control.onclick=()=>{mode=key===mode?'line':key;renderChart()};
  }
  window.addEventListener('boardview',event=>{
    const {view,views:catalog,ctx}=event.detail;
    const changed=document.body.dataset.view!==view;
    views.render(view,catalog,ctx,selectMetric,inspectDay);
    if(changed){
      mode=view==='analytics'?'bar':'line';
      renderChart();
    }
  });
  for(const button of document.querySelectorAll('[data-days]')){
    button.onclick=()=>{
      days=Number(button.dataset.days);
      if(mode==='compare')mode='line';
      for(const b of document.querySelectorAll('[data-days]'))b.setAttribute('aria-pressed',String(b===button));
      renderMetrics();renderChart();renderLayout();renderSources();
    };
  }
  new ResizeObserver(()=>{if(board&&mode!=='table')renderChart()}).observe($('chart'));
  function printChart(active){
    printing=active&&document.body.dataset.view==='journal';
    if(board&&mode!=='table')renderChart();
  }
  window.addEventListener('beforeprint',()=>printChart(true));
  window.addEventListener('afterprint',()=>printChart(false));
  refresh();
})();
