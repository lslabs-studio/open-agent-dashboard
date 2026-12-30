/* Project the same saved cards into Studio. Comparisons come from figures.py. */
(() => {
  'use strict';
  const preview=window.OPEN_AGENT_DASHBOARD_PREVIEW;
  const {lang,tx}=window.BoardLocale;
  const file=preview.skill;
  const data={...file,lang,words:lang===file.lang?file.words:null,invitation:file.invitations[lang]||file.invitation};
  const {L,headline,named,day}=attachShare(data);
  const sources=new Map();
  const checks=[];
  const width=data.window;

  function periods(card){
    const end=card.end;
    if(!end)return {};
    const back=days=>new Date(Date.parse(end)-days*86400000).toISOString().slice(0,10);
    if(['entry','level','today'].includes(card.basis)){
      return {start:end,end,previous_start:card.before,previous_end:card.before};
    }
    return {start:back(width-1),end,previous_start:back(2*width-1),previous_end:back(width)};
  }

  function sourceState(card){
    if(card.error==='waiting')return 'pending';
    if(card.error)return 'error';
    if(card.stale)return 'stale';
    return card.points.length?'ok':'pending';
  }
  function recordSource(card,id){
    const status=sourceState(card);
    const existing=sources.get(id);
    const priority={ok:0,pending:1,stale:2,error:3};
    if(existing&&priority[existing.status]>=priority[status])return;
    sources.set(id,{
      id,status,kind:card.provider,provider:card.provider,label:card.source,
      target:card.about,last_success:card.at
    });
  }
  function checkStatus(card){
    if(card.error)return 'unavailable';
    if(card.stale)return 'stale';
    if(card.change==null)return card.why==='gap'?'missing':'no_baseline';
    return card.alert?'alert':'ok';
  }
  function comparison(card,metric){
    const latest=['level','entry'].includes(card.basis);
    const aggregation=latest?tx('最新'):({
      sum:tx('合計'),today:L.today,perday:L.perday,avg:tx('平均值')
    })[card.basis];
    const status=checkStatus(card);
    const comparable=status==='ok'||status==='alert';
    return {
      ...periods(card),source_id:metric.source_id,metric_id:card.id,label:metric.label,
      aggregation,status,good:card.good,unit:metric.unit,
      point_label:latest&&card.end?L.level(day(card.end)):card.basis==='today'?L.today:null,
      current:card.value,previous:card.previous,change_pct:comparable?card.change:null,
      reason:L[card.why]||'',
      action:card.error==='failed'?L.error:card.stale?L.stale(day(card.end)):''
    };
  }
  const metrics=data.cards.map(card=>{
    const id=card.id.slice(0,card.id.lastIndexOf('.'));
    recordSource(card,id);
    const unit=card.unit.replace(/^currency:/,'');
    const decimal=card.points.some(([,value])=>!Number.isInteger(value));
    const metric={
      id:card.id,source_id:id,key:card.id.slice(id.length+1),label:named(card),unit,
      currency:card.unit.startsWith('currency:')?unit:null,
      format:unit==='%'?'percent':decimal?'decimal':'number',
      points:card.points.map(([day,value])=>({day,value}))
    };
    checks.push(comparison(card,metric));
    return metric;
  });
  document.body.dataset.initial=data.look;
  const view=preview.templates.views[data.look];
  preview.mode=data.example?tx('離線示範'):tx('本機版');
  preview.boards=[{
    id:data.slug,title:data.title+(data.example?' · '+L.flag:''),goal:data.question,
    updated_at:data.updated,timezone:Intl.DateTimeFormat().resolvedOptions().timeZone,
    metrics,sources:[...sources.values()],
    warnings:[...new Set(checks.filter(c=>c.action).map(c=>sources.get(c.source_id).label+' · '+c.action))],
    insights:{
      headline:headline(),checks,window_days:checks.some(c=>c.point_label)?null:width,drop_pct:data.alert,
      alert_count:checks.filter(c=>c.status==='alert').length
    },
    layout:{view:data.look,templates:[view.starter],blocks:preview.templates.presets[view.starter].blocks,wide:[]}
  }];
  if(!data.example)setInterval(()=>{
    if(!document.querySelector('dialog[open]'))location.reload();
  },9e5);
})();
