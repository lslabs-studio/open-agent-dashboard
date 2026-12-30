/* Whole-page layouts use one board, one metric selection and one set of dates. */
(() => {
  'use strict';
  const {tx}=window.BoardLocale;
  const {n}=window.DashboardWidgets;
  const {svg}=window.DashboardPlots;
  const $=id=>document.getElementById(id);
  const finite=Number.isFinite;
  const paths={
    growth:'M3 19h18M5 15l5-5 4 3 7-8m-6 0h6v6',
    analytics:'M3 12V5a2 2 0 0 1 2-2h5v9H3Zm11 9V3h5a2 2 0 0 1 2 2v16h-7ZM3 16h7v5H5a2 2 0 0 1-2-2v-3Z',
    signal:'M2 12h5l3-9 4 18 3-9h5',
    flow:'M3 4h6v6H3zM15 14h6v6h-6zM9 7h4a5 5 0 0 1 5 5v2M6 10v2a5 5 0 0 0 5 5h4',
    journal:'M6 3h9l4 4v14H5V3h1Zm8 0v5h5M9 12h6m-6 4h4',
    calendar:'M4 5h16v16H4zM8 3v4m8-4v4M4 10h16M8 14h.2m3.8 0h.2m3.8 0h.2M8 17.5h.2m3.8 0h.2',
    rank:'M8 5h13M8 12h10M8 19h7M3 5h.1M3 12h.1M3 19h.1',
    changes:'M12 3v18M4 7h8m0 5h8m-13 5h5',
    wall:'M3 4h18v13H3zM12 17v4M7 21h10M9 4v13M9 10h12',
    expand:'M4 10V4h6m4 0h6v6m0 4v6h-6m-4 0H4v-6',
    add:'M12 5v14M5 12h14',
    home:'M3 10 12 3l9 7v11h-6v-7H9v7H3z',
    metrics:'M3 20h18M5 16V9m5 7V4m5 12v-5m5 5V6',
    settings:'M4 7h9m5 0h2M4 17h3m5 0h8M15.5 4.5v5M9.5 14.5v5',
    agents:'M4 7h16a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V9a2 2 0 0 1 2-2ZM12 7V3h3M8 12v2m8-2v2m-6 3h4',
    gallery:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
    print:'M6 8V3h12v5M6 17H3V8h18v9h-3M6 14h12v7H6zM17 11h1',
    clock:'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0ZM12 7v5l3 2',
    export:'M3 15v5h18v-5M12 3v12m-5-5 5 5 5-5',
    share:'M4 10v11h16V10M12 15V3m-5 5 5-5 5 5',
    moon:'M20.6 14A9 9 0 0 1 10 3.3 9 9 0 1 0 20.6 14Z',
    sun:'M17 12a5 5 0 1 1-10 0 5 5 0 0 1 10 0ZM12 2v1m0 18v1M2 12h1m18 0h1M5 5l1 1m12 12 1 1M5 19l1-1M18 6l1-1',
    locked:'M5 10h14v11H5zM8 10V7a4 4 0 1 1 8 0v3m-4 4v3',
    sidebar:'M3 5h18v14H3ZM9 5v14',
    menu:'M4 6h16M4 12h16M4 18h16',
    close:'M6 6l12 12M18 6 6 18',
    alert:'M12 8v5m0 3v.1M11 4 2 20h20L13 4a1.1 1.1 0 0 0-2 0Z',
    check:'M4 12l5 5L20 6',
    compare:'M3 8h17m-4-4 4 4-4 4M21 16H4l4-4m-4 4 4 4',
    next:'M5 12h14m-6-6 6 6-6 6',
    pulse:'M4 19h16M5 15l4-4 3 2 6-7',
    peak:'M4 19l6-14 4 8 3-5 5 11H4Z',
    search:'M16 10a6 6 0 1 1-12 0 6 6 0 1 1 12 0Zm-1 5 5 5',
    ig:'M8 3h8a5 5 0 0 1 5 5v8a5 5 0 0 1-5 5H8a5 5 0 0 1-5-5V8a5 5 0 0 1 5-5Zm8 9a4 4 0 1 1-8 0 4 4 0 0 1 8 0Zm1.5-5.5v.2',
    x:'M4 4h4l12 16h-4ZM20 4l-7 8M4 20l7-8',
    package:'M12 3 4 7v10l8 4 8-4V7l-8-4ZM4 7l8 4 8-4M12 11v10M8 5l8 4',
    article:'M12 6c-2-1.5-5-2-8-2v14c3 0 6 .5 8 2 2-1.5 5-2 8-2V4c-3 0-6 .5-8 2Zm0 0v14',
    repo:'M5 6v12m0-7h8a5 5 0 0 0 5-5m-11-2a2 2 0 1 1-4 0 2 2 0 1 1 4 0Zm0 16a2 2 0 1 1-4 0 2 2 0 1 1 4 0ZM20 4a2 2 0 1 1-4 0 2 2 0 1 1 4 0Z'
  };
  function icon(key,size=18){
    const mark=svg('svg',{width:size,height:size,viewBox:'0 0 24 24','aria-hidden':'true'});
    mark.append(svg('path',{d:paths[key]||paths.analytics,fill:'none',stroke:'currentColor','stroke-width':1.8,
      'stroke-linecap':'round','stroke-linejoin':'round'}));
    return mark;
  }
  function channel(row){
    const s=[row?.kind,row?.provider,row?.label].filter(Boolean).join(' ').toLowerCase();
    if(/gsc|search|搜尋/.test(s))return 'search';
    if(/instagram|\big\b/.test(s))return 'ig';
    if(/\bx\b|twitter/.test(s))return 'x';
    if(/npm|pypi/.test(s))return 'package';
    if(/wikipedia/.test(s))return 'article';
    if(/github|repo/.test(s))return 'repo';
    if(/ga4|analytics/.test(s))return 'metrics';
    return 'analytics';
  }
  function mark(row){
    const type=channel(row);
    const badge=n('span','channel ch-'+type);
    badge.append(icon(type,17));
    return badge;
  }
  function button(title,cls,click){
    const b=n('button',cls);
    b.type='button';
    b.setAttribute('aria-label',title);
    b.onclick=click;
    return b;
  }
  // Keep numeric cells numeric. Prevent user-defined labels from becoming spreadsheet formulas.
  function quoted(s) {
    const value=String(s??'');
    const safe=/^\s*[=+@-]/u.test(value)?"'"+value:value;
    return '"'+safe.replaceAll('"','""')+'"';
  }
  function download(ctx) {
    const rows=[tx('日期,指標,數值,單位')];
    for(const r of ctx.rows){
      for(const p of r.points){
        rows.push([p.day,quoted(r.m.label),finite(p.value)?p.value:'',quoted(r.m.unit)].join(','));
      }
    }
    const url=URL.createObjectURL(new Blob(['\ufeff'+rows.join('\r\n')],{type:'text/csv;charset=utf-8'}));
    const a=n('a');
    a.href=url;
    a.download='OpenAgent-'+ctx.days+'d.csv';
    document.body.append(a);
    a.click();a.remove();
    setTimeout(()=>URL.revokeObjectURL(url),30000);
  }
  const media=matchMedia('(prefers-color-scheme:dark)');
  const compact=matchMedia('(max-width: 980px)');
  let manual=null,activeView,collapsed=null;
  function theme(){
    const dark=manual??(['signal','calendar','journal'].includes(activeView)||media.matches);
    document.documentElement.dataset.scheme=dark?'dark':'light';
    const node=$('theme');
    node.replaceChildren(icon(dark?'sun':'moon'));
    node.title=dark?tx('切換淺色'):tx('切換深色');
    node.setAttribute('aria-label',node.title);
  }
  // Offline copies have no local service, so they keep a plain logo.
  function linkHome(jump){
    if(window.OPEN_AGENT_DASHBOARD_PREVIEW||location.protocol==='file:')return;
    const brand=document.querySelector('.brand');
    const logo=n('a','brand');
    logo.append(...brand.childNodes);
    logo.title=tx('回首頁');
    const create=n('a','nav-link');
    create.id='new-board';
    create.title=tx('新增看板');
    create.append(icon('add'),n('span','',create.title));
    logo.href=create.href='/home';
    brand.replaceWith(logo);
    jump.append(create);
  }
  function menu(open=false){
    const mobile=compact.matches;
    const visible=mobile&&open;
    $('scrim').hidden=!visible;
    $('rail').inert=mobile&&!open;
    $('open-rail').hidden=!mobile||$('rail').hidden;
    $('open-rail').setAttribute('aria-expanded',String(visible));
    $('open-rail').setAttribute('aria-label',visible?tx('關閉導覽'):tx('開啟導覽'));
    $('open-rail').replaceChildren(icon(visible?'close':'menu',20));
    document.body.classList.toggle('rail-open',visible);
    if(visible)$('jump').querySelector('button')?.focus();
  }
  function jumpTo(node){
    menu();
    window.DashboardEditions.reveal(node);
    node.scrollIntoView({block:'start'});
    if(compact.matches)node.focus({preventScroll:true});
  }
  function resizeRail(){
    const control=$('toggle-sidebar');
    const small=activeView==='analytics'?false:collapsed??['signal','flow','journal','calendar'].includes(activeView);
    control.hidden=compact.matches||$('rail').hidden;
    control.title=small?tx('展開側欄'):tx('收合側欄');
    control.setAttribute('aria-label',control.title);
    control.setAttribute('aria-expanded',String(!small));
    if(activeView==='analytics'){
      control.title=tx('切換導覽');control.setAttribute('aria-label',control.title);
      control.setAttribute('aria-expanded',String(document.body.classList.contains('pl-open')));
    }
    document.body.classList.toggle('narrow',!control.hidden&&small);
  }
  function bind(){
    window.DashboardEditions.setup();
    window.DashboardSurfaces.setup();
    menu();
    theme();
    compact.addEventListener('change',()=>{menu();resizeRail()});
    $('toggle-sidebar').replaceChildren(icon('sidebar'));
    $('toggle-sidebar').onclick=()=>{if(activeView==='analytics'){document.body.classList.toggle('pl-open');resizeRail();return}collapsed=!document.body.classList.contains('narrow');resizeRail()};
    media.addEventListener('change',theme);
    $('theme').onclick=()=>{manual=document.documentElement.dataset.scheme!=='dark';theme()};
    $('open-rail').onclick=()=>menu($('scrim').hidden);
    $('scrim').onclick=()=>menu();
    document.addEventListener('keydown',e=>{
      if(e.key==='Escape'&&!$('scrim').hidden){menu();$('open-rail').focus()}
    });
    for(const [id,key] of [['export','export'],['open-studio','gallery'],['print-view','print']])$(id).prepend(icon(key,16));
    $('share')?.replaceChildren(icon('share'));
    $('print-view').onclick=()=>window.print();
    const fullscreen=$('fullscreen');
    fullscreen.prepend(icon('expand',16));
    fullscreen.onclick=async()=>{
      try{
        if(document.fullscreenElement)await document.exitFullscreen();
        else await document.documentElement.requestFullscreen();
      }catch{fullscreen.textContent=tx('無法進入全螢幕')}
    };
    document.addEventListener('fullscreenchange',()=>{
      fullscreen.replaceChildren(icon('expand',16),document.fullscreenElement?tx('退出全螢幕'):tx('全螢幕'));
      fullscreen.hidden=activeView!=='wall'&&!document.fullscreenElement;
    });
    $('open-studio').onclick=()=>window.DashboardStudio.open();
    const jump=$('jump');
    jump.append(n('small','rail-label',tx('工作區')));
    for(const [title,key,id] of [[tx('看板總覽'),'home','top'],[tx('指標明細'),'metrics','chart'],[tx('Agent 協作'),'agents','collaboration'],[tx('分析區塊'),'gallery','layout-tools']]){
      const anchor=$(id);
      anchor.tabIndex=-1;
      const b=button(title,'nav-link',()=>jumpTo(anchor));
      b.append(icon(key),n('span','',title));
      b.dataset.to=id;
      b.title=title;
      jump.append(b);
    }
    linkHome(jump);
    const indicator=()=>{
      const list=Array.from(jump.querySelectorAll('button'));
      const visible=list.filter(b=>$(b.dataset.to).getClientRects().length);
      const top=b=>$(b.dataset.to).getBoundingClientRect().top;
      const current=window.scrollY<25?list[0]:visible.filter(b=>top(b)<122).sort((a,b)=>top(b)-top(a))[0]||list[0];
      for(const b of list)b.classList.toggle('current',b===current);
    };
    document.addEventListener('scroll',indicator,{passive:true});
    indicator();
  }
  function viewButtons(views){
    const tray=$('views');
    if(tray.children.length)return;
    tray.append(n('small','rail-label',tx('版面風格')));
    for(const [key,config] of Object.entries(views)){
      const b=button(config.name,'nav-link',()=>{
        menu();
        window.DashboardStudio.pick(key);
        window.scrollTo(0,0);
        if(compact.matches)$('open-rail').focus();
      });
      b.dataset.pickView=key;
      b.dataset.reference=config.title;
      b.title=config.name+' · '+config.description;
      b.append(icon(key),n('span','',config.name),n('span','view-dot'));
      tray.append(b);
    }
  }
  function clear(){
    window.DashboardEditions.nav(null);
    window.DashboardSurfaces.reset();
    $('rail').hidden=true;
    menu();resizeRail();
    $('feature').replaceChildren();
    $('export').hidden=true;
    $('export').onclick=null;
    document.body.classList.remove('has-rail');
  }
  function render(view,views,ctx,pick,inspect){
    if(view!==activeView){collapsed=null;document.body.classList.remove('su-opened')}
    activeView=view;
    window.DashboardEditions.nav(view,ctx);
    document.body.dataset.view=view;
    document.body.classList.add('has-rail');
    if($('rail').hidden){$('rail').hidden=false;menu()}
    resizeRail();
    $('export').hidden=!ctx.rows.some(r=>r.points.length);
    $('export').onclick=()=>download(ctx);
    $('print-view').hidden=view!=='journal';
    $('fullscreen').hidden=!document.fullscreenEnabled||(view!=='wall'&&!document.fullscreenElement);
    $('view-name').textContent=views[view].name;
    viewButtons(views);
    for(const b of $('views').querySelectorAll('button'))b.setAttribute('aria-pressed',String(b.dataset.pickView===view));
    const {flow,signal,analytics}=window.DashboardEditions;
    const surfaces=window.DashboardSurfaces;
    surfaces.prepare(view,ctx,pick);
    const builder={flow,signal,analytics}[view]||surfaces[view];
    $('feature').hidden=!builder;
    $('feature').replaceChildren();
    if(builder)$('feature').append(builder(ctx,pick,inspect));
    const a=ctx.board.automation;
    const frequency=a?.weekday==null?tx('每天'):tx('每週')+window.BoardLocale.weekdays[a.weekday];
    const label=a?.daily_at?frequency+' '+a.daily_at:tx('資料更新');
    $('rail-info').title=[label,a?.state].filter(Boolean).join(' · ');
    $('rail-info').replaceChildren(icon('clock',16),n('strong','',label));
    const symbol=$('brief').classList.contains('unknown')?'clock':ctx.board.insights?.alert_count?'alert':'check';
    $('alert-icon').replaceChildren(icon(symbol,16));
    theme();
  }
  window.DashboardViews={bind,render,clear,icon,channel,mark};
})();
