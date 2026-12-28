/* Each workspace has its own navigation, charts and controls. All read the same board. */
(() => {
  'use strict';
  const {tx}=window.BoardLocale;
  const {n}=window.DashboardWidgets;
  const {svg,short,curve,segments}=window.DashboardPlots;
  const $=id=>document.getElementById(id);
  const finite=Number.isFinite;
  const fmt=v=>finite(v)?v.toLocaleString('en-US',Math.abs(v)<1&&v?{maximumSignificantDigits:4}:{maximumFractionDigits:2}):'—';
  const compact=new Intl.NumberFormat('en',{notation:'compact',maximumFractionDigits:1});
  const pct=v=>finite(v)?(v>0?'↗ ':v<0?'↘ ':'')+fmt(Math.abs(v))+'%':'—';
  const value=(v,m)=>fmt(v)+(finite(v)&&m?.format==='percent'?'%':'');
  const icon=(key,size)=>window.DashboardViews.icon(key,size);
  const tag=(name,cls,...kids)=>{
    const node=n(name,cls);
    node.append(...kids);
    return node;
  };
  const block=(cls,...children)=>tag('div',cls,...children);
  const btn=(title,cls,action,...content)=>{
    const b=tag('button',cls,...(content.length?content:[title]));
    b.type='button';
    b.title=title;
    b.setAttribute('aria-label',title);
    b.onclick=action;
    return b;
  };
  const toggle=(b,on)=>b.setAttribute('aria-pressed',String(on));
  const delta=(v,good)=>n('span',good==='none'?'':(good==='down'?v>0:v<0)?'ed-loss':'ed-gain',pct(v));
  function reveal(node){
    if(document.body.classList.contains('edition')&&$('scene').contains(node)){
      $('scene').hidden=false;
      $('ed-more').setAttribute('aria-expanded','true');
    }
  }
  function jump(node){
    reveal(node);
    node.scrollIntoView({block:'start'});
  }
  const source=(ctx,r)=>ctx.board.sources.find(s=>s.id===r?.m.source_id);
  const sorted=row=>[...row.values].sort((a,b)=>b.value-a.value);
  const vals=row=>row.values.map(p=>p.value);
  const empty=()=>n('p','ed-empty',tx('等待來源交付資料'));
  let uid=0;
  function scale(values,zero){
    const lo=Math.min(...values),hi=Math.max(...values);
    const span=hi-lo||Math.abs(hi)||1;
    const low=zero?Math.min(lo,0):lo-span*.12;
    const high=zero?Math.max(hi,0):hi+span*.12;
    const target=(high-low||1)/5;
    const base=10**Math.floor(Math.log10(target));
    const step=[1,1.5,2,2.5,3,4,5,6,8,10].find(k=>k*base>=target)*base;
    const start=Math.floor(low/step)*step;
    const count=Math.max(1,Math.ceil((high-start)/step));
    return {start,range:step*count,ticks:Array.from({length:count+1},(_,i)=>start+i*step)};
  }
  function series(svgNode,item,x,y,skin){
    const points=item.data.map(v=>({value:v}));
    const color=item.color;
    const id='fill-'+(++uid);
    if(skin!=='sz'){
      const g=svg('linearGradient',{id,x1:0,y1:0,x2:0,y2:1});
      for(const [offset,alpha] of [[0,({pl:.16,sb:.75})[skin]??.09],[1,0]]){
        g.append(svg('stop',{offset,'stop-color':color,'stop-opacity':alpha}));
      }
      svgNode.append(g);
    }
    const group=svg('g',{class:'ed-series'});
    for(const set of segments(points,x,y)){
      const d=curve(set,!['sz','sb'].includes(skin));
      if(skin!=='sz')group.append(svg('path',{d:d+' L'+set.at(-1)[0]+',240 L'+set[0][0]+',240 Z',fill:'url(#'+id+')'}));
      group.append(svg('path',{d,fill:'none',stroke:color,'stroke-width':skin==='pl'?2.1:1.85,'vector-effect':'non-scaling-stroke'}));
      if(set.length===1)group.append(svg('circle',{cx:set[0][0],cy:set[0][1],r:3,fill:color}));
    }
    svgNode.append(group);
    return group;
  }
  function axes(plot,ticks,days,skin){
    if(!['su','sb'].includes(skin))ticks.forEach((v,i)=>{
      const t=block('ed-y',n('span','',compact.format(+v.toPrecision(7))));
      t.style.bottom=100*i/(ticks.length-1)+'%';
      plot.append(t);
    });
    const count=Math.min(days.length,['su','sb'].includes(skin)?2:skin==='sz'?6:10);
    for(let j=0;j<count;j++){
      const i=Math.round(j*(days.length-1)/Math.max(1,count-1));
      const t=block('ed-x',n('span','',short(days[i])));
      t.style.left=(days.length===1?50:i*100/(days.length-1))+'%';
      if(j===Math.floor(count/2))t.classList.add('ed-center');
      t.dataset.align=j===0?'start':j===count-1?'end':'center';
      plot.append(t);
    }
  }
  function chart(skin,days,items,label,sync=null){
    const all=items.flatMap(item=>item.data.filter(finite));
    if(!all.length)return {node:empty(),groups:[]};
    const plot=block('ed-plot'+(sync?' scope-track':''));
    const node=block('ed-chart '+skin+'-chart',plot);
    const {start,range,ticks}=scale(all,skin==='pl');
    const pos=i=>days.length===1?.5:i/(days.length-1);
    const x=i=>pos(i)*800,y=v=>240*(1-(v-start)/range);
    axes(plot,ticks,days,skin);
    const graph=svg('svg',{viewBox:'0 0 800 240',preserveAspectRatio:'none','aria-hidden':true});
    const groups=items.map(item=>series(graph,item,x,y,skin));
    const tip=block('ed-tip'),cursor=block('ed-cursor');
    plot.append(graph,cursor,tip);
    plot.tabIndex=0;
    plot.setAttribute('role','slider');
    for(const [attr,v] of Object.entries({label,valuemin:0,valuemax:days.length-1}))plot.setAttribute('aria-'+attr,v);
    let index=days.length-1;
    function display(i,show){
      index=i;
      const a=pos(i)*100;
      cursor.style.left=a+'%';
      tip.style.left=Math.max(0,Math.min(plot.clientWidth-158,plot.clientWidth*a/100-75))+'px';
      cursor.hidden=tip.hidden=!show;
      tip.replaceChildren(n('b','',days[i]));
      cursor.replaceChildren();
      items.forEach((item,j)=>{
        if(groups[j].style.display==='none')return;
        const v=item.data[i];
        const dot=n('i');
        dot.style.background=item.color;
        const reading=block('',dot,n('span','',item.name),n('b','',value(v,item.m)));
        tip.append(reading);
        if(!finite(v))return;
        const pin=dot.cloneNode();
        pin.style.top=y(v)/2.4+'%';
        cursor.append(pin);
      });
      plot.setAttribute('aria-valuenow',i);
      plot.setAttribute('aria-valuetext',tip.textContent);
    }
    plot.showDate=display;
    display(index,false);
    if(sync)sync.readers.push(display);
    const update=(i,show=true)=>sync?sync.move(i,show):display(i,show);
    const seek=e=>{
      const box=plot.getBoundingClientRect();
      update(Math.round(Math.min(1,Math.max(0,(e.clientX-box.left)/box.width))*(days.length-1)));
    };
    plot.onpointermove=plot.onpointerdown=seek;
    plot.onpointerleave=e=>{if(e.pointerType!=='touch')update(index,false)};
    plot.onfocus=()=>update(index);
    plot.onblur=()=>update(index,false);
    plot.onkeydown=e=>{
      const k={ArrowLeft:index-1,ArrowRight:index+1,Home:0,End:days.length-1}[e.key];
      if(e.key==='Escape')update(index,false);
      if(k!==undefined){e.preventDefault();update(Math.max(0,Math.min(days.length-1,k)))}
    };
    return {node,groups};
  }
  const line=(row,color)=>({name:row.m.label,color,m:row.m,data:row.points.map(p=>p.value)});
  const dates=row=>row.points.map(p=>p.day);
  function expand(panel,label,cls){
    const control=btn(label,cls,()=>{
      const open=panel.classList.toggle('expanded');
      toggle(control,open);
      document.body.classList.toggle('ed-max',open);
      if(open){
        control.focus();
      }
    },icon('expand',16));
    return control;
  }
  function report(groups,paint){
    const panel=block('pl-report'),head=block('pl-tabs'),body=block('pl-list');
    const select=k=>{
      for(const tab of head.querySelectorAll('.pl-tab'))toggle(tab,tab.textContent===k);
      const {rows,first,last}=groups[k];
      body.replaceChildren(block('pl-label',first,n('span','',last)));
      const high=Math.max(1,...rows.map(r=>Math.abs(r.weight||0)));
      for(const row of rows){
        const bar=btn(row.label,'pl-line',row.action,
          row.mark||n('span','pl-num',row.prefix||''),n('span','',row.label),n('b','',row.text));
        bar.style.setProperty('--share',Math.abs(row.weight||0)/high);
        bar.style.setProperty('--paint',paint);
        body.append(bar);
      }
      if(!rows.length)body.append(empty());
    };
    for(const k of Object.keys(groups))head.append(btn(k,'pl-tab',()=>select(k)));
    head.append(expand(panel,tx('切換完整清單'),'pl-expand'));
    select(Object.keys(groups)[0]);
    panel.append(head,body);
    return panel;
  }
  function trafficChart(row){
    const holder=block('pl-focus');
    function draw(points){
      const sample={m:row.m,points};
      const figure=chart('pl',dates(sample),[line(sample,'var(--pl-line)')],row.m.label);
      holder.replaceChildren(figure.node);
      const plot=holder.querySelector('.ed-plot');
      if(points!==row.points){
        const period=short(points[0].day)+' – '+short(points.at(-1).day);
        holder.prepend(btn(tx('還原完整區間'),'pl-reset',()=>draw(row.points),period+'　×'));
      }
      if(!plot)return;
      plot.title=tx('拖曳查看區間，按 Esc 還原');
      const shade=block('pl-brush');
      plot.append(shade);
      let start=null;
      const index=e=>{
        const box=plot.getBoundingClientRect();
        const ratio=Math.max(0,Math.min(1,(e.clientX-box.left)/box.width));
        return Math.round(ratio*(points.length-1));
      };
      plot.addEventListener('pointerdown',e=>{
        if(!e.isPrimary||e.button!==0)return;
        start=index(e);
        plot.setPointerCapture(e.pointerId);
      });
      plot.addEventListener('pointermove',e=>{
        if(start===null||!e.isPrimary||points.length<2)return;
        shade.style.left=100*Math.min(start,index(e))/(points.length-1)+'%';
        shade.style.width=100*Math.abs(start-index(e))/(points.length-1)+'%';
      });
      const cancel=()=>{start=null;shade.style.width='0'};
      plot.onpointercancel=cancel;
      plot.onpointerup=e=>{
        if(start===null||!e.isPrimary)return;
        const end=index(e),first=Math.min(start,end),last=Math.max(start,end);
        cancel();
        if(last>first)draw(points.slice(first,last+1));
      };
      plot.addEventListener('keydown',e=>{
        if(e.key==='Escape'&&points!==row.points)draw(row.points);
      });
    }
    draw(row.points);
    return holder;
  }
  function analytics(ctx,pick){
    const {focus,rows,board}=ctx;
    if(!focus)return empty();
    const root=block('pl-overview');
    const stats=block('pl-stats');
    for(const row of rows){
      const tab=btn(row.m.label,'pl-stat',()=>pick(null,row.m.id),
        n('span','',row.m.label),n('small','',finite(row.check.current)?(ctx.period||7)+tx(' 天')+' '+(row.check.aggregation||tx('比較')):tx('最近一天')),
        block('',n('b','',value(row.check.current??row.last,row.m)),delta(row.check.change_pct,row.check.good)));
      tab.title=finite(row.check.current)?(ctx.period||7)+tx(' 天比較 · ')+row.m.label:tx('最近一天 · ')+row.m.label;
      toggle(tab,focus===row);
      stats.append(tab);
    }
    requestAnimationFrame(()=>{
      const item=stats.querySelector('[aria-pressed=true]');
      if(item)stats.scrollLeft=item.offsetLeft-stats.offsetLeft-(stats.clientWidth-item.clientWidth)/2;
    });
    const main=block('pl-main',stats,trafficChart(focus));
    const sources=(key,heading)=>({first:tx('來源'),last:heading,rows:rows.map(r=>({
      mark:window.DashboardViews.mark(source(ctx,r)),label:r.m.label,text:key==='last'?value(r.last,r.m):pct(r.check.change_pct),
      weight:key==='last'?r.last:r.check.change_pct,action:()=>pick(null,r.m.id)
    })).sort((a,b)=>(b.weight??-Infinity)-(a.weight??-Infinity))});
    const channels=report({
      [tx('各項指標')]:sources('last',tx('最近一天')),
      [tx('漲跌幅')]:sources('pct',(ctx.period||7)+tx(' 天比較')),
      [tx('資料來源')]:{first:tx('平台'),last:tx('就緒狀態'),rows:board.sources.map(s=>({
        label:s.label,mark:window.DashboardViews.mark(s),text:s.status==='ok'?tx('已交付'):tx('查看狀態'),action:()=>pick(s.id)
      }))}
    },'var(--pl-a)');
    const ordered=sorted(focus);
    const daily=points=>({first:tx('日期'),last:focus.m.label,rows:points.map((p,i)=>({
      prefix:String(i+1).padStart(2,'0'),label:p.day,text:value(p.value,focus.m),weight:p.value,
      action:()=>{
        main.querySelector('.pl-reset')?.click();
        const el=main.querySelector('.ed-plot');
        if(el){
          if(daysPanel.classList.contains('expanded'))daysPanel.querySelector('.pl-expand').click();
          el.focus();el.showDate(dates(focus).indexOf(p.day),true);
        }
      }
    }))});
    const daysPanel=report({[tx('最高日')]:daily(ordered),[tx('最低日')]:daily([...ordered].reverse()),[tx('每日數字')]:daily([...focus.values].reverse())},'var(--pl-b)');
    root.append(main,block('pl-grid',channels,daysPanel));
    return root;
  }
  const paints=['#079968','#dc3439','#ed872d','#3972ee','#a157da','#1595a1'];
  function movements(rows){
    const counts=[0,0,0,0];
    for(const row of rows)row.points.forEach(({value:v},i)=>{
      if(!finite(v))return;
      const prev=row.points[i-1]?.value;
      const key=!finite(prev)?3:v>prev?0:v<prev?1:2;
      counts[key]++;
    });
    return [tx('上升'),tx('下降'),tx('持平'),tx('起始')].map((name,i)=>({name,count:counts[i],paint:paints[i]})).filter(o=>o.count);
  }
  function river(ctx,pick,parts,total){
    if(!total)return empty();
    const shell=block('su-river');
    const feeds=ctx.board.sources.map((s,i)=>({
      name:s.label,paint:i%2?'#0f946e':'#0bb783',id:s.id,
      count:ctx.rows.filter(row=>row.m.source_id===s.id).reduce((sum,r)=>sum+r.values.length,0)
    })).filter(o=>o.count);
    const h=Math.max(235,Math.max(feeds.length,parts.length)*47);
    const graph=svg('svg',{viewBox:'0 0 400 '+h,preserveAspectRatio:'none','aria-hidden':true});
    shell.style.height=h+'px';
    shell.append(graph);
    const volume=h-Math.max(feeds.length,parts.length)*25;
    const start=(h-volume)/2;
    const side=(list,left)=>{
      let y=start;
      const gap=(h-volume)/list.length;
      list.forEach((item,i)=>{
        const height=volume*item.count/total;
        const t=y-start+gap*(i+.5);
        const x1=left?9:189,x2=left?180:391,mid=(x1+x2)/2;
        const a=left?t:y,b=left?y:t;
        const d='M'+[x1,a]+' C'+[mid,a,mid,b,x2,b]+' v'+height+' C'+[mid,b+height,mid,a+height,x1,a+height]+' Z';
        const path=svg('path',{d,fill:item.paint,opacity:'.12'});
        graph.append(path,svg('rect',{x:left?0:391,y:t,width:9,height,fill:item.paint,rx:2}));
        const label=left?btn(tx('查看 ')+item.name,'su-branch left',()=>pick(item.id)):block('su-branch right');
        label.replaceChildren(n('span','',item.name),n('small','',window.BoardLocale.plural(item.count,' 筆')));
        label.style.top=(t+height/2)+'px';
        label.onpointerenter=()=>path.setAttribute('opacity','.35');
        label.onpointerleave=()=>path.setAttribute('opacity','.12');
        shell.append(label);
        y+=height;
      });
    };
    side(feeds,true);side(parts,false);
    graph.append(svg('rect',{x:180,y:start,width:9,height:volume,fill:'#058558'}));
    shell.append(block('su-total',tx('日值'),n('b','',total+tx(' 筆'))));
    return shell;
  }
  function ring(parts,total){
    if(!total)return empty();
    const graphic=svg('svg',{viewBox:'0 0 200 200','aria-hidden':true});
    let offset=0;
    const list=block('su-parts');
    const amount=n('b','',total+tx(' 筆')),title=n('span','',tx('日值總數'));
    for(const {count,name,paint} of parts){
      const share=count*100/total;
      const arc=svg('circle',{cx:100,cy:100,r:94,fill:'none',stroke:paint,'stroke-width':5,pathLength:100,
        'stroke-dasharray':Math.max(.2,share-.65)+' 100','stroke-dashoffset':-offset,transform:'rotate(-90 100 100)'});
      const dot=n('i');
      dot.style.background=paint;
      const row=block('',dot,name,n('b','',count+tx(' 筆')),n('span','',fmt(share)+'%'));
      for(const el of [arc,row]){
        el.onpointerenter=()=>{amount.textContent=count+tx(' 筆');title.textContent=name;arc.setAttribute('stroke-width',8)};
        el.onpointerleave=()=>{amount.textContent=total+tx(' 筆');title.textContent=tx('日值總數');arc.setAttribute('stroke-width',5)};
      }
      offset+=share;
      graphic.append(arc);list.append(row);
    }
    return block('',block('su-ring',graphic,block('',title,amount)),list);
  }
  function fold(label,...content){
    const section=block('su-body',...content);
    const control=btn(label,'su-fold',()=>{
      section.hidden=!section.hidden;
      control.setAttribute('aria-expanded',String(!section.hidden));
    },n('span','','⌄'),label);
    control.setAttribute('aria-expanded','true');
    return block('su-card',control,section);
  }
  function answer(ctx,question){
    const text=question.toLowerCase();
    const row=ctx.rows.find(r=>[r.m.label,source(ctx,r)?.label].some(t=>t&&text.includes(t.toLowerCase())))||ctx.focus;
    if(/來源|来源|授权|授權|agent|交件|交付|受信|状況|delivery|status|source/.test(text))return ctx.board.sources.map(s=>s.label+' · '+(s.status==='ok'?tx('已交付'):tx('請檢查連線'))).join('\n')||tx('尚未連結來源');
    if(!row?.values.length)return tx('這個指標目前沒有可讀的日值。');
    const label=row.m.label;
    const item=p=>p.day+tx(' 的')+label+tx('為 ')+value(p.value,row.m)+tx('。');
    if(/最多|高|峰|最大|peak|high|max/.test(text))return item(sorted(row)[0]);
    if(/少|低|最小|low|min/.test(text))return item(sorted(row).at(-1));
    if(/平均|均值|mean|average/.test(text))return label+tx('在 ')+row.values.length+tx(' 筆有效資料中的平均值為 ')+value(vals(row).reduce((a,b)=>a+b,0)/row.values.length,row.m)+tx('。');
    if(/最近|最新|今天|latest|last|today/.test(text))return item(row.values.at(-1));
    if(/比較|比较|表現|表现|跌|漲|涨|變化|变化|増減|change|period/.test(text)){
      const c=row.check;
      return finite(c.change_pct)?label+tx('從 ')+value(c.previous,row.m)+tx(' 變為 ')+value(c.current,row.m)+tx('，')+(ctx.period||7)+tx(' 天變化 ')+pct(c.change_pct)+tx('。'):tx('尚未累積完整的兩期數據。');
    }
    return tx('我能從本機看板查詢最高日、最低日、平均值、漲跌與交件狀態。可在問題中加上指標名稱。');
  }
  function chat(ctx){
    const log=block('su-log');
    log.setAttribute('aria-live','polite');
    const ask=q=>{
      if(!q.trim())return;
      log.append(n('p','su-question',q),block('su-response',icon('agents'),n('span','',answer(ctx,q))));
      log.scrollTop=log.scrollHeight;
    };
    ask(tx('這一期表現如何？'));
    ask(tx('最高是哪天？'));
    const input=n('input');
    input.placeholder=tx('查詢看板數字…');
    input.setAttribute('aria-label',tx('輸入本機問題'));
    input.maxLength=160;
    const form=tag('form','su-compose',input,btn(tx('送出問題'),'',()=>form.requestSubmit(),'↑'));
    form.onsubmit=e=>{e.preventDefault();ask(input.value);input.value=''};
    const close=btn(tx('收合問答'),'',()=>{document.body.classList.remove('su-opened');document.body.classList.add('su-closed')},'×');
    const quick=block('su-quick',...[tx('平均值'),tx('最低日'),tx('交件狀態')].map(q=>btn(q,'',()=>ask(q))));
    return tag('aside','su-chat',block('su-chat-head',icon('agents'),tx('看板問答'),n('small','',tx('本機查詢')),close),log,quick,form);
  }
  function flow(ctx,pick){
    const {board,focus}=ctx;
    const parts=movements(ctx.rows);
    const total=parts.reduce((sum,r)=>sum+r.count,0);
    const feeds=board.sources.map(s=>{
      const role=board.automation?.roles?.find(r=>r.source_id===s.id);
      const metric=ctx.rows.find(r=>r.m.source_id===s.id)?.m;
      return btn(tx('查看 ')+s.label,'flow-node',()=>pick(s.id,metric?.id),
        window.DashboardViews.mark(s),block('',s.label,n('small','',role?.agent||tx('本機來源'))),n('span','',role?.status||s.status));
    });
    const choice=n('select');
    choice.setAttribute('aria-label',tx('切換趨勢指標'));
    for(const r of ctx.rows)choice.add(new Option(r.m.label,r.m.id,false,r===focus));
    choice.onchange=()=>pick(null,choice.value);
    const trend=focus?chart('su',dates(focus),[line(focus,'#079568')],focus.m.label).node:empty();
    const a=block('su-stack',fold(tx('資料流向'),river(ctx,pick,parts,total),n('p','su-note',tx('每筆日值依前一日的變化分類，缺報後重新起算。'))),
      fold(tx('Agent 交件'),...feeds));
    const b=block('su-stack',fold(tx('最新數值'),choice,n('strong','su-number',value(focus?.last,focus?.m)),
      block('su-delta',delta(focus?.check.change_pct,focus?.check.good),tx('較前 ')+(ctx.period||7)+tx(' 天 · 期間比較')),trend),
      fold(tx('變化分布'),ring(parts,total)));
    return block('su-dashboard',a,b,chat(ctx));
  }
  function timeline(ctx){
    const ends=ctx.rows.flatMap(r=>dates(r)).sort();
    if(!ends.length)return [];
    const first=Date.parse(ends[0]),end=Date.parse(ends.at(-1));
    const count=Math.min(ctx.days,Math.round((end-first)/86400000)+1);
    return Array.from({length:count},(_,i)=>new Date(end-(count-1-i)*86400000).toISOString().slice(0,10));
  }
  function monitor(title,days,items,sync){
    const panel=block('sz-panel');
    const {node,groups}=chart('sz',days,items,title,sync);
    const legend=block('sz-legend');
    items.forEach((item,i)=>{
      const dot=n('i');
      dot.style.borderColor=item.color;
      const b=btn(item.name,'',()=>{
        const visible=groups[i].style.display==='none';
        groups[i].style.display=visible?'':'none';
        toggle(b,visible);
        sync.move(sync.position,false);
      },dot,item.name);
      b.disabled=!groups.length;
      toggle(b,true);
      legend.append(b);
    });
    panel.append(block('sz-head',title,expand(panel,tx('放大 ')+title,'sz-expand')),node,legend);
    return panel;
  }
  function distribution(ctx,pick,aligned){
    const panel=block('sz-panel sz-stats');
    const table=n('table','sz-table');
    const head=n('tr'),body=n('tbody');
    const rows=ctx.rows.map((row,index)=>{
      const data=aligned[index].data.filter(finite).sort((a,b)=>a-b);
      const quantile=q=>data[Math.ceil(q*data.length)-1];
      return {row,cells:[row.m.label,quantile(.5),quantile(.95),quantile(.99),data.length,row.check.change_pct]};
    });
    let column=-1,descending=true;
    function draw(){
      body.replaceChildren();
      for(const {row,cells} of rows){
        const link=btn(row.m.label,'',()=>{pick(null,row.m.id);jump($('scene'))});
        const tr=tag('tr','scope-lane',tag('td','',link));
        tr.title=row.m.label+' · '+(row.m.unit||'');
        cells.slice(1).forEach((v,i)=>tr.append(tag('td','',i===4?delta(v,row.check.good):fmt(v))));
        body.append(tr);
      }
    }
    const sort=i=>{
      descending=column!==i||!descending;
      column=i;
      for(const th of head.children)th.removeAttribute('aria-sort');
      head.children[i].setAttribute('aria-sort',descending?'descending':'ascending');
      const direction=descending?-1:1;
      rows.sort(({cells:a},{cells:b})=>{
        if(a[i]==null||b[i]==null)return Number(a[i]==null)-Number(b[i]==null);
        return direction*(i?a[i]-b[i]:a[i].localeCompare(b[i]));
      });
      draw();
    };
    [tx('指標'),'P50','P95','P99',tx('筆數'),tx('週期變化')].forEach((t,i)=>head.append(tag('th','',btn(t,'',()=>sort(i)))));
    table.append(tag('thead','',head),body);
    draw();
    panel.append(block('sz-head',tx('指標統計'),btn(tx('下載 CSV'),'sz-download',()=>$('export').click(),icon('export',14),tx('下載 CSV'))),block('sz-scroll',table));
    return panel;
  }
  function signal(ctx,pick){
    const days=timeline(ctx);
    const current=n('output');
    const slider=n('input');
    slider.type='range';slider.disabled=!days.length;
    slider.min=0;slider.max=Math.max(0,days.length-1);
    slider.setAttribute('aria-label',tx('同步比對日期'));
    const sync={readers:[],move(i,show){
      this.position=i;
      slider.value=i;
      current.textContent=days[i]||'—';
      for(const read of this.readers)read(i,show);
    }};
    slider.oninput=()=>sync.move(Number(slider.value),true);
    slider.onblur=()=>sync.move(Number(slider.value),false);
    const paints=['#ff5386','#a2da27','#ffc62d','#6a9fff','#bf89ff','#40d0d3'];
    const seriesRows=ctx.rows.map((r,i)=>{
      const map=new Map(r.points.map(p=>[p.day,p.value]));
      return {...line(r,paints[i%paints.length]),data:days.map(day=>map.get(day))};
    });
    const indexed=seriesRows.map(item=>{
      const ref=item.data.find(v=>finite(v)&&v!==0);
      return {...item,m:null,data:item.data.map(v=>finite(v)&&ref?v/ref*100:null)};
    });
    const focus=seriesRows[ctx.rows.indexOf(ctx.focus)];
    const second=seriesRows.find(r=>r!==focus&&r.data.some(finite));
    const change=focus&&{name:tx('逐日變化'),m:{format:'percent'},data:focus.data.map((v,i)=>{
      const prev=focus.data[i-1];
      return finite(v)&&prev?(v-prev)/Math.abs(prev)*100:null;
    })};
    const lower=second||change;
    const grid=block('sz-grid',
      monitor(tx('相對走勢 · 首筆非零值 = 100'),days,indexed,sync),
      monitor(focus?.name||tx('指標'),days,focus?[{...focus,color:'#48c785'}]:[],sync),
      monitor(lower?.name||tx('逐日變化'),days,lower?[{...lower,color:'#48d89d'}]:[],sync),
      distribution(ctx,pick,seriesRows));
    sync.move(Math.max(0,days.length-1),false);
    return block('sz-workspace',grid,block('scope-axis',n('span','',tx('同步日期')),slider,current));
  }
  function nav(view,ctx){
    const bar=$('edition-nav');
    const active=['analytics','flow','signal'].includes(view);
    document.body.classList.toggle('edition',active);
    document.body.classList.remove('ed-max','pl-open');
    bar.replaceChildren();
    const studio=$('open-studio');
    const more=$('ed-more');
    const pending=active&&!ctx.rows.some(row=>row.values.length);
    const changed=pending!==document.body.classList.contains('ed-pending');
    document.body.classList.toggle('ed-pending',pending);
    more.hidden=!active||pending;
    if(active){
      const count=ctx.board.insights?.alert_count;
      more.textContent=tx('指標明細與交件紀錄')+(count?' · '+window.BoardLocale.plural(count,' 項達到提醒門檻'):'');
    }
    if(!active||changed||document.body.dataset.view!==view){
      $('scene').hidden=active&&!pending;
      more.setAttribute('aria-expanded',String(!$('scene').hidden));
    }
    const feature=$('feature');
    if(!active){
      document.querySelector('.actions').append(studio);
      $('scene').prepend(feature);
      return;
    }
    const options=n('select','ed-range');
    options.setAttribute('aria-label',tx('顯示天數'));
    for(const days of [7,14,28])options.add(new Option(tx('最近 ')+days+tx(' 天'),days,false,ctx.days===days));
    options.onchange=()=>document.querySelector('[data-days="'+options.value+'"]').click();
    const title=n('strong','ed-name',ctx.board.title);
    title.title=ctx.board.title;
    const tab=(text,id)=>btn(text,'ed-tab',()=>jump($(id==='feature'&&pending?'top':id)));
    if(view==='analytics'){
      const ready=ctx.board.sources.filter(s=>s.status==='ok').length;
      bar.append(title,btn(tx('查看交件狀態'),'pl-status',()=>jump($('collaboration')),ready+tx(' 個來源已交付')));
    }else if(view==='signal'){
      bar.append(tab(tx('總覽'),'feature'),tab(tx('指標明細'),'scene'),tab(tx('來源狀態'),'collaboration'),title);
    }else{
      bar.append(n('span','su-path',tx('工作區　›')),title,btn(tx('切換看板問答'),'su-open',()=>{
        const mobile=matchMedia('(max-width:1150px)').matches;
        document.body.classList.toggle(mobile?'su-opened':'su-closed');
      },icon('agents',17),tx('問答')));
    }
    bar.append(options);
    bar.after(studio);
    more.before(feature);
  }
  function setup(){
    const more=btn(tx('展開或收合明細'),'ed-more',()=>{
      $('scene').hidden=!$('scene').hidden;
      more.setAttribute('aria-expanded',String(!$('scene').hidden));
    });
    more.id='ed-more';
    more.hidden=true;
    more.setAttribute('aria-controls','scene');
    $('scene').before(more);
    document.querySelector('.crumb').after(Object.assign(n('div','ed-nav'),{id:'edition-nav'}));
    const hide=e=>{
      if(e.key!=='Escape'&&e.target.closest('#rail,#toggle-sidebar'))return;
      if(document.body.classList.contains('pl-open')){
        document.body.classList.remove('pl-open');
        $('toggle-sidebar').setAttribute('aria-expanded','false');
      }
    };
    document.addEventListener('click',hide);
    document.addEventListener('keydown',e=>{
      if(e.key!=='Escape')return;
      hide(e);
      document.body.classList.remove('su-opened');
      document.querySelector('#feature .expanded :is(.pl-expand,.sz-expand)')?.click();
    });
  }
  window.DashboardEditions={nav,setup,analytics,signal,flow,reveal,movements,chart,line,dates,block,btn,toggle,source,empty,fmt,value,delta};
})();
