/* Only the owner form writes a shared layout. Viewer choices stay in this browser. */
(() => {
  'use strict';
  const {tx}=window.BoardLocale;
  const {n,render,context} = window.DashboardWidgets;
  const $ = id => document.getElementById(id);
  const home=$('template-gallery'), owner=$('layout-editor'), tools=$('layout-tools');
  const offline=window.OPEN_AGENT_DASHBOARD_PREVIEW;
  let catalog, ctx, board, selection, saved, storageOK=true;
  let category=tx('全部'), filter='', draft, dialog, library, right, result, notice, save, browse;
  let thumbnails,trial=false;
  let pending=location.hash==='#templates'||document.body.dataset.start==='templates';
  const scale=new ResizeObserver(entries=>{
    for(const entry of entries){
      entry.target.style.setProperty('--ratio',entry.contentRect.width*.9/680);
    }
  });
  function removeThumbs(node){
    for(const frame of node.querySelectorAll('.st-frame'))scale.unobserve(frame);
  }
  const entries=()=>Object.entries(catalog.presets);
  const keys=spec=>spec.templates.map(key=>catalog.presets[key]);
  const available=ids=>[...new Set(ids.flatMap(key=>catalog.presets[key].blocks))];
  const summary=spec=>spec?keys(spec).map(p=>p.name).join(' ＋ '):tx('自動搭配');
  const defaults=ids=>({templates:ids,blocks:available(ids),wide:[]});
  function valid(spec){
    if(!spec||![spec.templates,spec.blocks,spec.wide].every(x=>Array.isArray(x)&&x.length===new Set(x).size))return false;
    if(spec.view!==undefined&&(typeof spec.view!=='string'||!Object.hasOwn(catalog.views,spec.view)))return false;
    const ids=spec.templates;
    if(!ids.length||ids.length>catalog.max||!ids.every(key=>typeof key==='string'&&Object.hasOwn(catalog.presets,key)))return false;
    const list=available(ids);
    return spec.blocks.length>0&&spec.blocks.every(id=>list.includes(id))&&spec.wide.every(id=>spec.blocks.includes(id));
  }
  function button(text,click,cls=''){
    const b=n('button','st-btn '+cls,text);
    b.type='button';
    b.addEventListener('click',click);
    return b;
  }
  function example(){
    const sources=[],roles=[],metrics=[],checks=[];
    const details=[
      ['search',tx('搜尋點擊'),'Search Console',856,0.73],
      ['ig',tx('IG 瀏覽'),'Muse',8960,1.14],
      ['x',tx('X 瀏覽'),'Grok Bot',3152,0.95]
    ];
    const pattern=[.81,.93,.99,.87,1.1,1.33,1.16,1.03,.88,1.1,1.22,.95,.85,1.1];
    details.forEach(([id,label,agent,mean,rate],i)=>{
      sources.push({id,label,status:i===2?'pending':'ok',last_success:'2026-12-28'});
      roles.push({label,source_id:id,agent,status:i===2?tx('等候交件'):tx('已交件')});
      const points=Array.from({length:28},(_,k)=>({
        day:'2026-12-'+String(k+1).padStart(2,'0'),
        value:i===2&&k===12?null:Math.round(mean*pattern[(k+i*3)%14]*(k>20?rate:1))
      }));
      const sum=start=>points.slice(start,start+7).reduce((v,p)=>v+p.value,0);
      const previous=sum(14),current=sum(21),change=(current-previous)*100/previous;
      checks.push({metric_id:id,previous,current,change_pct:change,aggregation:tx('合計'),
        start:points[21].day,end:points[27].day,previous_start:points[14].day,previous_end:points[20].day,
        status:change<=-20?'alert':'ok',action:tx('先核對曝光與點閱率的變化。')});
      metrics.push({id,label,points,unit:tx('次'),format:'number'});
    });
    return context({sources,metrics,automation:{roles,ready:2},insights:{window_days:7,drop_pct:20,checks}},'search',28);
  }
  const sample=example();
  function thumb(key){
    const preset=catalog.presets[key];
    if(!thumbnails.has(key)){
      const sheet=n('div','st-mini');
      const spec=defaults([key]);
      if(spec.blocks.length===3)spec.wide.push(spec.blocks[0]);
      render(sheet,spec,sample,catalog);
      thumbnails.set(key,sheet);
    }
    const frame=n('div','st-frame');
    frame.setAttribute('aria-hidden','true');
    frame.dataset.tone=preset.tone;
    frame.append(thumbnails.get(key).cloneNode(true));
    scale.observe(frame);
    return frame;
  }
  function tile(key,preset,action,selected){
    const card=button('',action,'st-card');
    card.dataset.template=key;
    card.setAttribute('aria-label',preset.name);
    card.setAttribute('aria-pressed',String(selected));
    const row=n('div','st-line');
    row.append(n('strong','',preset.name),n('span','st-tick',selected?'✓':'+'));
    card.append(thumb(key),row,n('span','st-desc',preset.description));
    card.title=preset.description+' · '+preset.inspired.join(' / ');
    return card;
  }
  const viewOf=spec=>spec?.view||catalog.presets[spec?.templates[0]]?.view;
  function screen(view){
    if(offline?.skill)return thumb(catalog.views[view].starter);
    const cover=n('div','st-screen');
    const file=view+'-'+window.BoardLocale.lang;
    const url=offline?offline.covers?.[file]:'/static/cover-'+file+'.webp';
    if(url)cover.style.backgroundImage='url("'+url+'")';
    else cover.textContent=catalog.views[view].en;
    return cover;
  }
  function inspectCover(view){
    const frame=n('div','st-pan');
    const target=n('button','st-enlarge');
    target.type='button';
    const hint=n('span','st-zoom-hint',tx('點圖放大'));
    target.setAttribute('aria-label',tx('放大示範圖'));
    target.append(screen(view));
    frame.append(target);
    target.onclick=e=>{
      const {left,top,width,height}=target.getBoundingClientRect();
      const x=e.detail?(e.clientX-left)/width:.5;
      const y=e.detail?(e.clientY-top)/height:.5;
      const expanded=target.classList.toggle('expanded');
      target.setAttribute('aria-label',expanded?tx('縮小示範圖'):tx('放大示範圖'));
      hint.textContent=expanded?tx('捲動查看，點圖縮小'):tx('點圖放大');
      if(expanded){
        frame.scrollLeft=x*target.offsetWidth-frame.clientWidth/2;
        frame.scrollTop=y*target.offsetHeight-frame.clientHeight/2;
      }else frame.scrollTo(0,0);
    };
    return [frame,hint];
  }
  function zoom(view){
    const box=n('dialog','st-zoom');
    box.setAttribute('aria-label',tx('放大版面示意圖'));
    const bar=n('div','st-line');
    const keys=Object.keys(catalog.views);
    const index=keys.indexOf(view);
    const load=i=>{
      view=keys[(i+keys.length)%keys.length];
      const prev=button('←',()=>load(keys.indexOf(view)-1),'st-outline');
      const next=button('→',()=>load(keys.indexOf(view)+1),'st-outline');
      prev.setAttribute('aria-label',tx('上一張'));
      next.setAttribute('aria-label',tx('下一張'));
      const close=button('×',()=>box.close(),'st-close');
      close.setAttribute('aria-label',tx('關閉預覽'));
      const use=button(tx('選用此版面'),()=>{chooseStyle(view);box.close()},'st-primary');
      bar.replaceChildren(prev,next,n('strong','',catalog.views[view].name),use,close);
      box.replaceChildren(bar,...inspectCover(view));
      if(box.open)next.focus();
    };
    load(index);
    box.onkeydown=e=>{
      if(e.key==='ArrowLeft'||e.key==='ArrowRight'){
        e.preventDefault();
        load(keys.indexOf(view)+(e.key==='ArrowLeft'?-1:1));
      }
    };
    box.onclose=()=>box.remove();
    document.body.append(box);
    box.showModal();
  }
  function closeTrial(){
    trial=false;
    $('try-view')?.remove();
    document.body.classList.remove('trying');
  }
  function returnToStudio(){
    if(!trial)return;
    closeTrial();
    localBoard();
    updateChoices();compose();
    dialog.showModal();
    document.body.classList.add('studio-open');
  }
  function tryLayout(){
    trial=true;
    dialog.close();
    const bar=n('div','st-floating');
    bar.id='try-view';
    const back=button(tx('回模板庫'),returnToStudio,'st-outline');
    const accept=button(tx('保留版面'),()=>apply(false),'st-primary');
    const next=button(tx('下一套'),()=>{
      const keys=Object.keys(catalog.views);
      pick(keys[(keys.indexOf(viewOf(draft))+1)%keys.length]);
      window.scrollTo(0,0);
    },'st-outline st-next-view');
    bar.append(n('strong','',tx('試看中')),back,next,accept);
    document.body.classList.add('trying');
    document.body.append(bar);
    localBoard();
    window.scrollTo(0,0);
    back.focus({preventScroll:true});
  }
  document.addEventListener('keydown',e=>{
    if(trial&&e.key==='Escape'&&!document.body.classList.contains('rail-open')){
      e.preventDefault();
      returnToStudio();
    }
  });
  function poster(view,meta,landing){
    const tile=button('',()=>landing?open(view):chooseStyle(view),'st-poster');
    tile.dataset.styleKey=view;
    if(landing)tile.dataset.template=meta.starter;
    tile.setAttribute('aria-label',meta.name);
    tile.title=meta.description;
    const cover=screen(view);
    const label=n('div','st-poster-title');
    label.append(n('strong','',meta.name),n('span','',meta.name===meta.title?meta.en:meta.title));
    tile.append(cover,label,n('span','st-desc',meta.description),n('span','st-vcheck','✓'));
    return tile;
  }
  function collection(landing){
    const wall=n('div','st-wall');
    for(const [view,meta] of Object.entries(catalog.views)){
      const tile=poster(view,meta,landing);
      tile.setAttribute('aria-pressed',String(view===viewOf(selection)));
      wall.append(tile);
    }
    return wall;
  }
  function chooseStyle(view){
    if(!draft.templates.length)draft=defaults([catalog.views[view].starter]);
    draft.view=view;
    updateChoices();
    compose();
    right.scrollTop=0;
    notice.textContent=tx('已選「')+catalog.views[view].name+tx('」，可另外搭配分析區塊。');
  }
  function gallery(){
    const title=n('div','st-line');
    const caption=n('div');
    caption.append(n('h2','',tx('挑選看板版面')),n('p','',tx('下方是示範資料。略過這一步，系統會依需求搭配。')));
    title.append(caption,button(tx('瀏覽 ')+entries().length+tx(' 套區塊組合'),()=>open(),'st-outline'));
    home.replaceChildren(title,collection(true));
    home.hidden=false;
    let bar=$('pick-summary');
    if(!bar){
      bar=n('div','st-chosen');
      bar.id='pick-summary';
      $('create').after(bar);
    }
    const name=selection?catalog.views[viewOf(selection)].name+' · '+summary(selection):tx('自動搭配');
    bar.replaceChildren(button(tx('版面 · ')+name,()=>open(),'st-link'));
  }
  function stored(){
    try{
      const data=JSON.parse(localStorage.getItem(cacheKey()));
      if(data?.base===JSON.stringify(board.layout)&&valid(data.layout))return data.layout;
    }catch{storageOK=false}
    return null;
  }
  function cacheKey(){
    return 'open-agent-dashboard:layout:v1:'+(offline?'offline'+(document.body.dataset.initial||''):board.id);
  }
  function localBoard(){
    const spec=trial?draft:selection||saved;
    const view=viewOf(spec);
    document.body.dataset.styleKey=view;
    window.dispatchEvent(new CustomEvent('boardview',{detail:{view,views:catalog.views,ctx}}));
    if(trial)$('try-view').querySelector('strong').textContent=catalog.views[view].title;
    const heading=n('div','st-board-title');
    heading.append(n('strong','',tx('分析區塊')),n('small','',summary(spec)),n('span','',selection?tx('此瀏覽器'):saved.auto?tx('自動搭配'):tx('看板預設')));
    if(selection&&!storageOK)heading.lastChild.textContent=tx('僅本次檢視');
    if(trial)heading.lastChild.textContent=tx('試看中');
    tools.replaceChildren(heading,button(tx('編輯組合'),()=>open(),'st-outline'));
    tools.hidden=false;
    $('layout-widgets').hidden=false;
    render($('layout-widgets'),spec,ctx,catalog);
  }
  function pick(view){
    if(!board||!catalog||!saved||!Object.hasOwn(catalog.views,view))return;
    if(trial){draft.view=view;localBoard();return}
    draft=copy(selection||saved);
    draft.view=view;
    apply(false);
  }
  function clear(){
    closeTrial();
    if(dialog?.open)dialog.close();
    right?.replaceChildren();
    board=ctx=selection=saved=null;
    $('layout-widgets').replaceChildren();
    tools.replaceChildren();
  }
  function update(item,active,days){
    if(board?.id!==item.id||JSON.stringify(item.layout)!==JSON.stringify(board.layout)){
      if(dialog?.open)dialog.close();
      closeTrial();
      selection=null;
      saved=null;
    }
    board=item;
    ctx=context(item,active,days);
    if(catalog&&tools){
      if(!saved){
        saved=valid(item.layout)?item.layout:defaults(['pulse']);
        selection=stored();
        const initial=offline&&document.body.dataset.initial;
        if(initial&&!selection&&Object.hasOwn(catalog.views,initial)){
          selection={...defaults([catalog.views[initial].starter]),view:initial};
        }
      }
      localBoard();
      if(pending)open();
    }
  }
  function mountEditor(){
    owner.hidden=false;
    const bar=n('div','st-line st-editor');
    bar.append(n('strong','', tx('看板版面 · ')+summary(saved)),button(tx('編輯模板'),()=>open(),'st-outline'));
    owner.append(bar);
    open();
  }
  function apply(reset){
    closeTrial();
    selection=reset?null:draft;
    if(tools){
      try{
        if(selection)localStorage.setItem(cacheKey(),JSON.stringify({base:JSON.stringify(board.layout),layout:selection}));
        else localStorage.removeItem(cacheKey());
        storageOK=true;
      }catch{storageOK=false}
      localBoard();
    } else {
      $('chosen-layout').value=selection?JSON.stringify(selection):'auto';
      if(owner)owner.requestSubmit();
      else gallery();
    }
    if(dialog?.open)dialog.close();
    if(home)$('goal').focus();
  }
  function toggle(key){
    let ids=draft.templates;
    if(ids.includes(key)){
      ids=ids.filter(k=>k!==key);
    }else{
      if(ids.length>=catalog.max){
        notice.textContent=tx('最多四套，請先移除一套。');
        return;
      }
      ids=[...ids,key];
    }
    const old=available(draft.templates), all=available(ids);
    const order=[...draft.blocks.filter(k=>all.includes(k)),...all.filter(k=>!old.includes(k))];
    draft={...draft,templates:ids, blocks:order.length?order:all,wide:draft.wide.filter(k=>order.includes(k))};
    notice.textContent='';
    updateChoices();
    compose();
  }
  function updateChoices(){
    for(const b of library.querySelectorAll('[data-template]')){
      const selected=draft.templates.includes(b.dataset.template);
      b.setAttribute('aria-pressed',String(selected));
      b.querySelector('.st-tick').textContent=selected?'✓':'+';
    }
    for(const b of browse.querySelectorAll('[data-style-key]')){
      b.setAttribute('aria-pressed',String(viewOf(draft)===b.dataset.styleKey));
    }
    const count=draft.templates.length;
    $('st-count').textContent=count+' / '+catalog.max+tx(' 套');
    $('st-switch').textContent=tx('預覽與排序 (')+count+')';
  }
  function showLibrary(){
    const q=filter.toLowerCase().trim();
    for(const b of browse.querySelectorAll('[data-style-key]')){
      const meta=catalog.views[b.dataset.styleKey];
      b.hidden=!!q&&![meta.name,meta.title,meta.en,meta.cn,meta.ja,meta.reference,meta.description,meta.hint,...meta.inspired].join(' ').toLowerCase().includes(q);
    }
    browse.querySelector('.st-overview').hidden=category!==tx('全部')||!browse.querySelector('[data-style-key]:not([hidden])');
    const list=entries().filter(([id,p])=>(category===tx('全部')||p.category===category)&&
      [id,p.name,p.description,p.category,...p.inspired,...p.blocks.map(k=>catalog.blocks[k])].join(' ').toLowerCase().includes(q));
    removeThumbs(library);
    library.replaceChildren();
    for(const [key,preset] of list)library.append(tile(key,preset,()=>toggle(key),draft.templates.includes(key)));
    if(!list.length)library.append(n('p','st-none',tx('沒有符合的區塊組合，請更換關鍵字或分類。')));
    result.textContent=list.length+tx(' 套 · 示範資料');
    updateChoices();
  }
  function restoreFocus(key,op){
    const row=right.querySelector('[data-item="'+key+'"]');
    const btn=row?.querySelector('[data-op="'+op+'"]:not(:disabled)')||row?.querySelector('button:not(:disabled)');
    btn?.focus({preventScroll:true});
  }
  let dragging;
  function sortable(row,key,idx){
    row.draggable=true;
    row.classList.add('st-sortable');
    row.ondragstart=e=>{
      dragging=key;
      e.dataTransfer.setData('text/plain',catalog.blocks[key]);
      e.dataTransfer.effectAllowed='move';
      row.classList.add('st-lift');
    };
    row.ondragend=()=>{
      dragging=null;
      row.classList.remove('st-lift');
      for(const r of right.querySelectorAll('.st-drop'))r.classList.remove('st-drop');
    };
    row.ondragover=e=>{
      if(!dragging||dragging===key)return;
      e.preventDefault();
      e.dataTransfer.dropEffect='move';
      row.classList.add('st-drop');
    };
    row.ondragleave=e=>{
      if(!row.contains(e.relatedTarget))row.classList.remove('st-drop');
    };
    row.ondrop=e=>{
      e.preventDefault();
      const from=draft.blocks.indexOf(dragging);
      if(from<0||from===idx)return;
      draft.blocks.splice(idx,0,draft.blocks.splice(from,1)[0]);
      dragging=null;
      compose();
    };
  }
  function itemRow(key,idx){
    const name=catalog.blocks[key], included=idx>=0, wide=draft.wide.includes(key);
    const row=n('div','st-item');
    row.dataset.item=key;
    const control=(op,mark,caption,disabled,fn)=>{
      const btn=button(mark,()=>{
        fn();
        compose();
        restoreFocus(key,op);
      },'st-tool');
      btn.setAttribute('aria-label',caption+' · '+name);
      btn.title=caption;
      btn.dataset.op=op;
      btn.disabled=disabled;
      row.append(btn);
      return btn;
    };
    row.append(n('span','',name));
    const move=offset=>draft.blocks.splice(idx+offset,0,draft.blocks.splice(idx,1)[0]);
    if(included){
      sortable(row,key,idx);
      control('up','↑',tx('上移'),idx===0,()=>move(-1));
      control('down','↓',tx('下移'),idx===draft.blocks.length-1,()=>move(1));
      control('width',wide?tx('縮回'):tx('全寬'),wide?tx('恢復欄寬'):tx('設為全寬'),false,()=>{
        draft.wide=wide?draft.wide.filter(k=>k!==key):[...draft.wide,key];
      }).setAttribute('aria-pressed',String(wide));
    }
    control('show',included?'−':'＋',included?tx('隱藏'):tx('加入'),included&&draft.blocks.length===1,()=>{
      if(included){
        draft.blocks.splice(idx,1);
        draft.wide=draft.wide.filter(k=>k!==key);
      }else draft.blocks.push(key);
    });
    return row;
  }
  function saveSpec(){
    if(!valid(draft))return;
    const spec={...copy(draft),view:viewOf(draft)};
    const blob=new Blob([JSON.stringify(spec,null,2)+'\n'],{type:'application/json'});
    const link=n('a');
    link.download='openagent-'+spec.view+'.json';
    link.href=URL.createObjectURL(blob);
    link.click();
    setTimeout(()=>URL.revokeObjectURL(link.href),30000);
    notice.textContent=tx('已匯出版面設定，未包含看板資料或授權。');
  }
  function importButton(){
    const field=n('input','st-file');
    field.type='file';field.hidden=true;field.accept='.json,application/json';
    field.onchange=async()=>{
      const file=field.files[0];field.value='';
      if(!file)return;
      const initial=draft;
      try{
        if(file.size>16384)throw Error();
        const spec=JSON.parse(await file.text());
        if(!dialog.open||draft!==initial)return;
        const supported=['view','templates','blocks','wide'];
        if(!valid(spec)||Object.keys(spec).some(key=>!supported.includes(key)))throw Error();
        draft=copy(spec);
        updateChoices();compose();switchPane('preview');
        right.scrollTop=0;
        notice.textContent=tx('已載入版面，確認後再套用。');
      }catch{
        notice.textContent=tx('無法匯入，請選擇由模板庫匯出的 JSON。');
      }
    };
    const load=button(tx('匯入版面'),()=>field.click(),'st-link st-load-spec');
    load.title=tx('從 JSON 載入組合、順序與欄寬');
    return [field,load];
  }
  function compose(){
    const selected=keys(draft);
    const head=n('div','st-line');
    const download=button(tx('匯出版面'),saveSpec,'st-link st-save-spec');
    download.disabled=!selected.length;
    download.title=tx('只匯出版面設定，不含資料與授權');
    head.append(n('h3','',tx('我的組合')),...importButton(),download);
    removeThumbs(right);
    right.replaceChildren(head);
    save.disabled=!selected.length;
    if(!selected.length){
      right.append(n('p','st-none',tx('選擇第一套模板，再加入其他模板，就能一起調整。')));
      return;
    }
    const view=viewOf(draft);
    const info=catalog.views[view];
    const viewTitle=n('div','st-current');
    viewTitle.append(n('b','',info.name),n('small','',info.name===info.title?info.en:info.title));
    const choice=button(tools?tx('用目前資料試看'):tx('放大示範畫面'),()=>tools?tryLayout():zoom(view),tools?'st-trial':'st-zoom-in');
    const mockup=button('',()=>tools?tryLayout():zoom(view),'st-cover');
    mockup.setAttribute('aria-label',choice.textContent+' · '+info.name);
    mockup.append(screen(view));
    viewTitle.append(choice);
    const recommend=button(tx('改用建議搭配'),()=>{
      draft={...defaults([info.starter]),view};
      updateChoices();compose();
      notice.textContent=tx('套用了「')+catalog.presets[info.starter].name+tx('」的建議區塊。');
    },'st-link st-recommend');
    recommend.title=tx('以「')+catalog.presets[info.starter].name+tx('」取代目前區塊');
    const blocks=n('div','st-line st-sets');
    blocks.append(n('h3','',tx('分析組合')),recommend);
    const guide=n('p','st-guide');
    guide.textContent=info.hint;
    right.append(viewTitle,mockup,guide,blocks);
    const chips=n('div','st-chips');
    selected.forEach((p,i)=>chips.append(button(p.name+' ×',()=>toggle(draft.templates[i]),'st-chip')));
    const tag=n('div','st-line st-edit-deck');
    const arrange=button(tx('排序與欄寬 ↓'),()=>right.querySelector('.st-arrange')?.scrollIntoView({block:'start'}),'st-link');
    tag.append(n('small','st-label',(ctx?tx('目前看板'):tx('示範資料'))+tx(' · 已合併重複區塊')),arrange);
    right.append(chips,tag);
    const preview=n('div','st-preview');
    const deck=n('div');
    render(deck,draft,ctx||sample,catalog);
    preview.append(deck);
    right.append(preview,n('h3','st-arrange',tx('區塊順序與欄寬')));
    const hidden=available(draft.templates).filter(key=>!draft.blocks.includes(key));
    for(const [i,key] of draft.blocks.entries())right.append(itemRow(key,i));
    if(hidden.length)right.append(n('small','st-label',tx('已隱藏')));
    for(const key of hidden)right.append(itemRow(key,-1));
    const sources=[...new Set([...info.inspired,...selected.flatMap(p=>p.inspired)]),'GridStack','React Grid Layout'];
    const refs=n('div','st-refs');
    refs.append(n('span','',tx('設計參考')));
    for(const name of sources){
      if(name==='GridStack')refs.append(n('span','',tx('版面編輯')));
      const a=n('a','',name);
      a.href='https://github.com/'+catalog.sources[name];
      a.rel='noreferrer noopener';
      a.target='_blank';
      refs.append(a);
    }
    right.append(refs);
  }
  function switchPane(pane){
    dialog.dataset.pane=pane;
    $('st-back').hidden=pane==='browse';
    $('st-switch').hidden=pane!=='browse';
  }
  function rememberDraft(){
    const key=cacheKey()+':language-draft';
    try{sessionStorage.setItem(key,JSON.stringify(draft))}catch{storageOK=false}
  }
  function recalledDraft(){
    if(!tools)return null;
    const key=cacheKey()+':language-draft';
    try{
      const data=sessionStorage.getItem(key);
      if(!data)return null;
      sessionStorage.removeItem(key);
      const spec=JSON.parse(data);
      return valid(spec)?copy(spec):null;
    }catch{return null}
  }
  // A language change reloads the start page. Keep the request and chosen layout.
  const requestKey='open-agent-dashboard:start-request';
  function rememberRequest(goal,examples){
    const example=examples.findIndex(b=>b.dataset.goal===goal.value);
    const data={goal:goal.value,example,layout:selection};
    try{sessionStorage.setItem(requestKey,JSON.stringify(data))}catch{storageOK=false}
  }
  function recallRequest(goal,examples){
    try{
      const data=JSON.parse(sessionStorage.getItem(requestKey));
      sessionStorage.removeItem(requestKey);
      if(!data)return;
      goal.value=examples[data.example]?.dataset.goal||data.goal;
      if(valid(data.layout)){
        selection=copy(data.layout);
        $('chosen-layout').value=JSON.stringify(selection);
      }
    }catch{storageOK=false}
  }
  function buildDialog(){
    dialog=n('dialog','st-modal');
    dialog.setAttribute('aria-labelledby','st-title');
    const top=n('div','st-line st-top');
    const heading=n('h2','',tx('模板庫'));
    heading.tabIndex=-1;
    heading.id='st-title';
    const count=n('span','st-chip');
    count.id='st-count';
    const close=button('×',()=>dialog.close(),'st-close');
    close.setAttribute('aria-label',tx('關閉模板庫'));
    top.append(heading,count,button(tx('清空選擇'),()=>{
      draft=defaults([]);notice.textContent='';showLibrary();compose();switchPane('browse');
    },'st-link'),close);
    const body=n('div','st-body');
    browse=n('div','st-browse');
    const field=n('input','st-search');
    field.type='search';
    field.placeholder=tx('搜尋模板、圖表或參考專案');
    field.setAttribute('aria-label',tx('搜尋模板'));
    field.oninput=()=>{
      filter=field.value;
      if(filter&&category!==tx('全部')){
        category=tx('全部');
        for(const tab of categories.children)tab.setAttribute('aria-pressed',String(tab.textContent===category));
      }
      showLibrary();browse.scrollTop=0;
    };
    const categories=n('div','st-tabs');
    for(const group of [tx('全部'),...new Set(entries().map(([,p])=>p.category))]){
      const tab=button(group,()=>{
        category=group;
        for(const el of categories.children)el.setAttribute('aria-pressed',String(tab===el));
        showLibrary();
      },'st-tab');
      tab.setAttribute('aria-pressed',String(group===category));
      categories.append(tab);
    }
    result=n('div','st-label');
    library=n('div','st-grid');
    right=n('div','st-composer');
    const overview=n('div','st-overview');
    const headingRow=n('div','st-line st-group');
    const section=n('div','st-line st-group');
    const jump=button(tx('混搭分析區塊 ↓'),()=>section.scrollIntoView({block:'start'}),'st-link');
    headingRow.append(n('h3','',tx('整頁版面')),n('small','st-label',Object.keys(catalog.views).length+tx(' 套 · 模擬資料')),jump);
    overview.append(headingRow,collection(false));
    const backToViews=button(tx('整頁版面 ↑'),()=>{
      category=tx('全部');
      for(const tab of categories.children)tab.setAttribute('aria-pressed',String(tab.textContent===category));
      field.value=filter='';showLibrary();browse.scrollTop=0;
    },'st-link');
    section.append(n('h3','',tx('分析區塊')),result,backToViews);
    if(tools)top.insertBefore(window.BoardLocale.chooser({id:'st-lang',hash:'templates',onChange:rememberDraft}),close);
    top.insertBefore(field,close);
    browse.append(overview,section,categories,library);
    body.append(browse,right);
    const foot=n('div','st-bottom');
    notice=n('span','st-notice');
    notice.setAttribute('role','status');
    const reset=button(tools?tx('還原看板預設'):tx('恢復自動搭配'),()=>apply(true),'st-link');
    const next=button('',()=>switchPane('preview'),'st-outline');
    const back=button(tx('回模板庫'),()=>switchPane('browse'),'st-outline');
    next.id='st-switch';back.id='st-back';
    save=button(owner?tx('儲存共用版面'):home?tx('選用組合'):tx('套用到此瀏覽器'),()=>apply(false),'st-primary');
    foot.append(reset,notice,next,back,save);
    dialog.append(top,body,foot);
    dialog.onclose=()=>{
      if(!dialog.open)document.body.classList.remove('studio-open');
      if(location.hash==='#templates')history.replaceState(null,'',location.href.split('#')[0]);
    };
    document.body.append(dialog);
  }
  function copy(spec){
    return {templates:[...spec.templates],blocks:[...spec.blocks],wide:[...spec.wide],view:spec.view};
  }
  function open(key){
    if(trial){returnToStudio();return}
    if(!catalog){pending=true;return}
    pending=false;
    if(!dialog)buildDialog();
    category=tx('全部');filter='';
    dialog.querySelector('.st-search').value='';
    for(const b of browse.querySelectorAll('.st-tab'))b.setAttribute('aria-pressed',String(b.textContent===category));
    const current=selection||saved;
    draft=recalledDraft()||(current?copy(current):defaults([]));
    if(key)chooseStyle(key);
    notice.textContent=tools?tx('只調整顯示，不影響資料或排程。'):'';
    browse.scrollTop=right.scrollTop=0;
    switchPane('browse');
    showLibrary();
    compose();
    dialog.showModal();
    document.body.classList.add('studio-open');
    $('st-title').focus({preventScroll:true});
  }
  async function start(){
    if(offline)catalog=offline.templates;
    else{
      const response=await fetch('/static/templates.json',{cache:'no-store'});
      if(!response.ok)throw Error();
      catalog=await response.json();
    }
    catalog=window.BoardLocale.catalog(catalog);
    thumbnails=new Map();
    if(home){
      const goal=$('goal');
      const examples=[...document.querySelectorAll('.goal-example')];
      $('timezone').value=Intl.DateTimeFormat().resolvedOptions().timeZone||'';
      recallRequest(goal,examples);
      gallery();
      window.addEventListener('languagechosen',()=>rememberRequest(goal,examples));
      for(const b of examples){
        b.hidden=false;
        b.onclick=()=>{goal.value=b.dataset.goal;goal.focus()};
      }
      const protect=()=>{
        const edited=!!goal.value.trim()&&!examples.some(x=>x.dataset.goal===goal.value);
        for(const b of examples)b.disabled=edited;
      };
      goal.addEventListener('input',protect);
      protect();
    }
    if(owner){
      const original=JSON.parse(owner.dataset.style);
      saved=valid(original)?original:defaults(['pulse']);
      mountEditor();
    }
    if(board)update(board,ctx.focus?.m.id,ctx.days);
    if(pending&&!tools)open();
    window.addEventListener('hashchange',()=>{
      pending=location.hash==='#templates'&&!dialog?.open;
      if(pending&&(!tools||board))open();
    });
  }
  window.DashboardStudio={update,clear,pick,open};
  start().catch(()=>{
    const target=home||owner||tools;
    if(target){
      if(tools)$('open-studio').hidden=true;
      target.hidden=false;
      target.textContent=tx('模板庫暫時無法載入，原有看板仍可使用。');
    }
  });
})();
