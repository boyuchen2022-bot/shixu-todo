'use strict';
Object.assign(icons,{
  chair:'M5 11V6a3 3 0 013-3h8a3 3 0 013 3v5M5 11h14a2 2 0 012 2v2a2 2 0 01-2 2H5a2 2 0 01-2-2v-2a2 2 0 012-2ZM6 17l-1 4m13-4 1 4',
  grid:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
  book:'M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5Q17 3 12 6v14',
  chart:'M3 20h18M6 16V8m6 8V3m6 13v-5',
  broom:'M13 10l4-7a1.6 1.6 0 013 1.5l-4 7M3 18l5-7q2-3 5-1l3 1.5q3 1.5 1.5 5L15 22zM7 19l2-3m1 4 2-3',
  info:'M21 12a9 9 0 11-18 0 9 9 0 0118 0ZM12 11v5m0-9v.5',
  expand:'M3 9V3h6m6 0h6v6M3 15v6h6m6 0h6v-6',
  minus:'M5 12h14', bolt:'M13 2L4 14h7l-1 8 10-13h-8z',
  wifi:'M2 8q10-9 20 0M5 12q7-7 14 0M8 16q4-4 8 0m-4 3v.5',
});
const study = {page:'seats', floor:'A', code:'A-01', zone:'', date:'', range:null, data:null, zoom:100, list:[], fetch:0};
const states = {available:'可用',occupied:'使用中',reserved:'已预约',cleaning:'清洁中',disabled:'暂停使用'};
const orderStates = {...states, reserved:'待签到', completed:'已结束', cancelled:'已取消',expired:'已过期'};
const headings = {
  seats:['座位预约','选择楼层和时段，找到适合你的自习座位'],
  orders:['我的预约','查看预约详情，办理签到、改签和离座'],
  all:['预约管理','查看并处理全部会员的预约记录'],
  plans:['学习计划','安排自习任务，记录完成进度'],
  stats:['自习记录','按实际签到与离座时间统计'],
  clean:['清洁维护','安排座位清洁、暂停使用和恢复开放'],
};
const admin = () => ui.user?.role === 'admin';
const badge = (key,map=states)=>`<span class="badge ${key}"><i></i>${map[key]}</span>`;
const hour = m => `${String(Math.floor(m/60)).padStart(2,'0')}:${String(m%60).padStart(2,'0')}`;
const minutes = s => Number(s.slice(0,2))*60 + Number(s.slice(3,5));
const byZone = s => !study.zone || study.zone===s.zone;
const selected = () => study.data?.seats.find(s=>s.code === study.code);
const formatDay = d => new Date(d+'T12:00:00').toLocaleDateString('zh-CN',{month:'long',day:'numeric',weekday:'long'});
const floorName = f => f==='A'?'一楼':'二楼';
const notice = text => `<div class="empty">${icon('chair')}<p>${text}</p></div>`;

function account() {
  const a = $('#account');
  a.innerHTML = ui.user ? `<button id="profile"><b>${escapeHTML(ui.user.username[0])}</b><span>${escapeHTML(ui.user.username)}</span>${icon('down')}</button>`
    : `<button id="login" class="primary">${icon('user')}登录 / 注册</button>`;
  $('#management').hidden = !admin();
  if (ui.user) $('#profile').onclick=()=>{
    modal('个人账号',`<div class="profile">${icon('user')}<b>${escapeHTML(ui.user.username)}</b> · ${roles[ui.user.role]}</div>
      <button id="logout" type="button" class="ghost">${icon('logout')}安全退出</button>`);
    $('#logout').onclick=()=>run($('#logout'),async()=>{
      await request('/auth/logout',{method:'POST'});
      signOutLocal();
    });
  };
  else $('#login').onclick = () => login();
  $('#new').hidden = !can('todo:create');
  ui.files.setup();
  ui.chat.close();
  ui.chat.setup();
}
function signOutLocal(){
  ui.session++;
  ui.user=null;
  ui.token='';
  sessionStorage.removeItem(ui.auth.key);
  $('#modal').close();
  $('#modal').replaceChildren();
  ui.todos = [];
  study.date='';
  study.range=null;
  study.list=[];
  study.data=null;
  for (const node of ['#rows','#orders','#stats','#clean','#detail','#recent']) $(node).replaceChildren();
  changeView('all');
  account();
  run(null,()=>navigate('seats'));
}
function login(after,register=false){
  const action=register?'注册':'登录';
  modal(action+' Hi 自习室',`
    <label>用户名<input required autocomplete="username" name="username" placeholder="请输入 3 至 32 位用户名" minlength="3" maxlength="32"></label>
    <label>密码<input required type="password" name="password" minlength="8" maxlength="128" autocomplete="${register?'new':'current'}-password" placeholder="至少 8 位"></label>
    <button type="button" id="switchMode">${register?'已有账号，去登录':'还没有账号？免费注册'}</button>`, async form=>{
      const session=await request('/auth/'+(register?'register':'login'),{method:'POST',data:Object.fromEntries(form)});
      ui.session++;
      ui.token=session.token;
      ui.user=session.user;
      sessionStorage.setItem(ui.auth.key,ui.token);
      $('#modal').close();
      account();
      await run(null,async()=>{
        await refreshSeats();
        if(after) await after();
      });
    },register?'注册并登录':'登录');
  $('#switchMode').onclick=()=>login(after,!register);
}
function signed(action){
  closeMenu();
  if (!ui.user) return login(action);
  return run(null,action);
}
function showAssistant(){
  if(!can('ai:use')) return toast('当前角色无自习助手权限',true);
  $('#chat').hidden=$('#chatShade').hidden=false;
  $('#message').focus();
  ui.chat.refreshStatus();
}
async function navigate(page){
  closeMenu();
  if(page!=='seats' && !ui.user) return login(()=>navigate(page));
  if(['all','clean'].includes(page) && !admin()) page='seats';
  study.page=page;
  document.querySelectorAll('.page').forEach(s=>s.hidden=s.id!==(page==='all'?'orders':page));
  document.querySelectorAll('[data-page]').forEach(b=>b.classList.toggle('active',b.dataset.page===page));
  [$('#headline').textContent,$('#subline').textContent]=headings[page];
  document.title=`Hi 自习室 · ${headings[page][0]}`;
  window.scrollTo(0,0);
  if(page==='plans') return reload();
  if(page==='clean'){
    study.range=null;
    study.date='';
  }
  if(page==='clean'||page==='seats') return refreshSeats();
  return orders();
}
async function refreshAfterChat(){
  if(study.page==='plans') return reload();
  if(['orders','all','stats'].includes(study.page)) return orders();
  return refreshSeats();
}
function jumpToSeat(code,range={}){
  study.code=code;
  study.floor=code[0];
  study.date=range.date||'';
  study.zone=$('#zone').value='';
  study.range=range.start&&range.end?{start:range.start,end:range.end}:null;
  run(null,()=>navigate('seats'));
}
async function refreshSeats(){
  const id=++study.fetch;
  const q=new URLSearchParams(study.range||{});
  if(study.date) q.set('date',study.date);
  const data=await request('/seats?'+q);
  if(id!==study.fetch) return;
  if(study.date && study.date<data.today){study.date='';study.range=null;return refreshSeats();}
  study.data=data;
  $('#day').textContent=formatDay(data.today);
  $('#date').min=data.today;
  $('#date').value=data.date;
  $('#mode').textContent=data.live?'实时座位':'按时段查看';
  $('#target').textContent=study.range?`${data.start} – ${data.end}`:data.live?'现在至闭馆':'全天';
  $('#updated').textContent=`${data.now} 更新`;
  if(study.page==='clean') return maintenance();
  if(study.page!=='seats') return;
  counts();
  displayFloor();
  daySummary();
}
function counts(){
  const seats=study.data.seats.filter(byZone);
  $('#counters').innerHTML=Object.entries({total:'总座位数',...states}).map(([key,label])=>
    `<div class="counter ${key}">${key==='total'?icon('chair'):key==='cleaning'?icon('broom'):'<i></i>'}
       <div>${label}<strong>${seats.filter(s=>key==='total'||s.status===key).length}<small>个</small></strong></div></div>`).join('');
  $('#legend').innerHTML=Object.keys(states).map(k=>badge(k)).join('');
}
function displayFloor(){
  if(!study.data) return;
  const seats=study.data.seats.filter(s=>s.floor===study.floor).map(s=>({...s,dim:!byZone(s)}));
  if(!seats.some(s=>s.code===study.code&&!s.dim)) study.code=seats.find(s=>!s.dim).code;
  document.querySelectorAll('[data-floor]').forEach(b=>b.setAttribute('aria-pressed',String(study.floor===b.dataset.floor)));
  window.renderFloor($('#floorCanvas'),seats,study.code,code=>{
    study.code=code;
    if (!byZone(selected())) {
      study.zone=$('#zone').value='';
      counts();
    }
    displayFloor();
    const expanded=$('#mapCard').classList.contains('expanded');
    if(expanded) toggleMap();
    if(innerWidth<=800||expanded) $('#detail').scrollIntoView({behavior:'smooth',block:'nearest'});
  });
  details(seats.filter(s=>!s.dim));
}
function details(seats){
  const s=selected(), b=s.booking;
  const maintenance=['cleaning','disabled'].includes(s.status);
  const props=[
    ['所在区域',`${floorName(s.floor)} · ${s.zone}`],['座位类型',s.type],
    ['预约日期',study.data.date],['开放时间','08:00 – 23:00'],
    ...(b?[[s.status==='occupied'?'使用时段':'预约时段',`${b.start} – ${b.end}`],['使用人',b.mine?'我':b.username||'其他会员']]:[]),
  ];
  $('#detail').innerHTML=`<div class="card-head"><h2>座位详情</h2>
      <div class="actions">${['left','right'].map((name,i)=>`<button class="icon" id="${name}" aria-label="${i?'下一个':'上一个'}座位">${icon(name)}</button>`).join('')}</div></div>
    <div class="seat-code">${s.code} ${badge(s.status)}</div>
    <div class="photo"><img src="/static/room.webp" alt="自习室座位环境示意"><small>环境示意</small></div>
    <dl>${props.map(([label,val])=>`<div><dt>${label}</dt><dd>${escapeHTML(val)}</dd></div>`).join('')}</dl>
    <div class="amenities"><span>${icon('bolt')}插座</span><span>${icon('wifi')}Wi-Fi</span><span>${icon('sun')}阅读灯</span></div>
    <div class="detail-cta">${b?.mine?orderActions(b):`<button id="reserve" class="primary" ${maintenance?'disabled':''}>
    ${icon('date')}${maintenance?'暂不可预约':b?'选择其他时段':'预约座位'}</button>`}
    ${admin()?'<button class="ghost" id="maintain">维护</button>':''}</div>`;
  ['left','right'].forEach((name,i)=>$('#'+name).onclick=()=>{
    study.code=seats[(seats.findIndex(x=>x.code===s.code)+(i?1:-1)+seats.length)%seats.length].code;
    displayFloor();
  });
  if($('#reserve')) $('#reserve').onclick=()=>signed(()=>bookSeat(s.code));
  if($('#maintain')) $('#maintain').onclick=()=>setMaintenance(s);
  if(b?.mine) wireActions($('#detail'),[b]);
}
function daySummary(){
  const {recent,slots,seats,date}=study.data;
  $('#times').innerHTML=`<div class="card-head"><h2>时段使用情况</h2><small>两层合计 · 已约及使用座位</small></div>
    <div class="slots">${slots.map(({time,count})=>`<button data-time="${time}" class="${study.range?.start===time?'chosen':''}">
      <span>${count}<small>/${seats.length}</small></span><div><i style="height:${count/seats.length*100}%"></i></div>${time}</button>`).join('')}</div>`;
  document.querySelectorAll('[data-time]').forEach(b=>b.onclick=()=>{
    const start=b.dataset.time;
    study.range={start,end:hour(Math.min(1380,minutes(start)+120))};
    run(b,refreshSeats);
  });
  $('#recent').innerHTML=`<div class="card-head"><h2>自习动态</h2><small>${date}</small></div>`+
    (recent.length?recent.slice(0,5).map(b=>`<div class="log-line"><span>${icon('user')}${escapeHTML(b.mine?'我':b.username||'会员')}</span>
      <b>${b.code}</b><span>${b.checked_at||b.start} – ${b.left_at||b.end}</span>${badge(b.status,orderStates)}</div>`).join(''):notice('当日还没有入座记录'));
}
function defaultPeriod(date,prefer=study.range){
  const {today,now}=study.data;
  const earliest=date===today?Math.max(480,Math.floor(minutes(now)/30)*30):480;
  let start=prefer?Math.max(earliest,minutes(prefer.start)):earliest;
  start=Math.min(1379,start);
  const end=prefer&&minutes(prefer.end)>start?minutes(prefer.end):Math.min(1380,start+120);
  return {start:hour(start),end:hour(end)};
}
function periodFields({start,end}){
  const all=Array.from({length:31},(_,i)=>hour(480+30*i));
  const menu=(key,current,values)=>`<label>${key==='start'?'开始':'结束'}时间<select name="${key}">${options(Object.fromEntries([...new Set([...values,current])].sort().map(v=>[v,v])),current)}</select></label>`;
  return `<div class="pair">${menu('start',start,all.slice(0,-1))}${menu('end',end,all.slice(1))}</div>`;
}
function bindRange(){
  const start=$('#dialogForm [name=start]'),end=$('#dialogForm [name=end]');
  start.onchange=()=>{
    if(end.value<=start.value) end.value=hour(Math.min(1380,Math.ceil(minutes(start.value)/30)*30+120));
  };
}
function periodDialog(){
  modal('选择自习时段',`<p class="note">${study.data.date} · 北京时间</p>${periodFields(study.range||defaultPeriod(study.data.date))}
    <button class="ghost" type="button" id="resetTime">恢复${study.data.date===study.data.today?'实时':'全天'}查看</button>`,async form=>{
      const range=Object.fromEntries(form);
      if(range.start>=range.end) throw new Error('结束时间须晚于开始时间');
      study.range=range;
      await refreshSeats();
    },'查询座位');
  $('#resetTime').onclick=()=>{
    $('#modal').close();
    study.range=null;
    run(null,refreshSeats);
  };
  bindRange();
}
function bookSeat(code,old){
  if(ui.user.role==='viewer') return toast('访客仅可查看座位，请联系管理员调整角色',true);
  const data=study.data;
  const seat=data.seats.find(s=>s.code===code);
  let date=old?.date||data.date;
  if(date<=data.today) date=data.now>='23:00'?isoDay(new Date(Date.parse(data.today+'T12:00:00')+86400000)):data.today;
  let range=old||defaultPeriod(date);
  if(!old&&date===data.date&&seat.booking&&seat.booking.start<range.end&&seat.booking.end>range.start){
    const later=Math.ceil(minutes(seat.booking.end)/30)*30;
    if(later<1380) range={start:hour(later),end:hour(Math.min(1380,later+120))};
    else {
      date=isoDay(new Date(Date.parse(date+'T12:00:00')+86400000));
      range=defaultPeriod(date,null);
    }
  }
  if(!old&&['cleaning','disabled'].includes(seat.status)) return toast('座位状态已变更，请重新选择',true);
  const choices=Object.fromEntries(data.seats.filter(s=>!['cleaning','disabled'].includes(s.status)).map(s=>[s.code,`${s.code} · ${s.zone}`]));
  modal(old?'修改预约 #'+old.id:'预约座位',`
    <label>座位<select name="code">${options(choices,code)}</select></label>
    <label>预约日期<input type="date" required name="date" min="${data.today}" value="${date}"></label>
    ${periodFields(range)}
    <label>自习备注（选填）<input name="note" maxlength="200" placeholder="如：复习高数第三章" value="${escapeHTML(old?.note)}"></label>
    <p class="note">开放时间 08:00 – 23:00（北京时间）。开始前 15 分钟起可在营业时间内签到，同一时段限订一个座位。</p>`,
    async form=>{
      const body=Object.fromEntries(form);
      const result=await request(old?'/bookings/'+old.id:'/bookings',{method:old?'PATCH':'POST',data:body});
      $('#modal').close();
      toast(`${old?'改签':'预约'}成功 · ${result.code} ${result.start} – ${result.end}`);
      study.code=body.code;
      study.floor=body.code[0];
      study.date=body.date;
      study.range={start:body.start,end:body.end};
      study.zone=$('#zone').value='';
      await run(null,refreshAfterChat);
    },old?'确认改签':'确认预约');
  bindRange();
}
const orderLabelsCN={checkin:'签到',leave:'结束自习',extend:'续时',edit:'改签',cancel:'取消预约'};
function orderActions(b){
  const actions=b.status==='reserved'?['checkin','edit','cancel']:b.status==='occupied'?['extend','leave']:[];
  return actions.map((key,i)=>`<button class="${i?'ghost':'primary'}" data-order="${b.id}" data-action="${key}">${orderLabelsCN[key]}</button>`).join('');
}
function wireActions(parent,list){
  parent.querySelectorAll('[data-order]').forEach(btn=>btn.onclick=()=>{
    const b=list.find(x=>x.id===Number(btn.dataset.order));
    const key=btn.dataset.action;
    if(key==='edit') return bookSeat(b.code,b);
    modal(orderLabelsCN[key],`<p class="message"><b>${b.code} · ${escapeHTML(b.username)}</b><br>${b.date}　${b.start} – ${b.end}</p>`+
      (key==='extend'?'<label>延长时间<select name="minutes"><option value="30">30 分钟</option><option value="60">1 小时</option><option value="120">2 小时</option></select></label>':
      `<p class="note">${{checkin:'请在到达座位后签到。',leave:'离座后，剩余时段将开放给其他会员。',cancel:'取消后将释放此时段。'}[key]}</p>`),async form=>{
        await request(`/bookings/${b.id}/${key}`,{method:'POST',data:key==='extend'?{minutes:Number(form.get('minutes'))}:undefined});
        $('#modal').close();
        toast(orderLabelsCN[key]+'成功');
        await run(null,refreshAfterChat);
      },'确认'+orderLabelsCN[key],key==='cancel'?'danger':'');
  });
}
async function orders(){
  const page=study.page;
  if(page!=='stats'&&$('#orders').dataset.page!==page){
    $('#orders').innerHTML=notice('正在查询预约…');
    $('#orders').dataset.page=page;
  }
  const list=await request('/bookings'+(page==='all'?'?all=true':''));
  if(page!==study.page) return;
  study.list=list;
  if(page==='stats'){
    const history=list.filter(b=>b.checked_at);
    const stats={'自习天数':new Set(history.map(x=>x.date)).size,'入座次数':history.length,'累计时长（分钟）':history.reduce((sum,b)=>sum+b.duration,0)};
    $('#stats').innerHTML=`<div class="metrics">${Object.entries(stats).map(([title,value])=>`<div class="card">${title}<strong>${value}</strong></div>`).join('')}</div>
      <article class="card sheet"><h2>签到记录</h2>${history.length?history.map(b=>`<div class="record"><b>${b.code}</b>
        <span>${b.date}</span><span>${b.checked_at} – ${b.left_at||'自习中'}</span><span>${b.duration} 分钟</span>${badge(b.status,orderStates)}</div>`).join(''):notice('签到后将在这里记录自习时长')}</article>`;
    return;
  }
  const groups=[['当前及后续预约',true],['历史记录',false]];
  $('#orders').innerHTML=groups.map(([title,live])=>{
    const rows=list.filter(b=>['reserved','occupied'].includes(b.status)===live);
    if(live) rows.sort((a,b)=>(a.date+a.start).localeCompare(b.date+b.start));
    return `<article class="card sheet"><div class="card-head"><h2>${title} <small>${rows.length}</small></h2>${live?'<button class="ghost" id="moreSeats">去选座</button>':''}</div>`+
      (rows.length?rows.map(b=>`<div class="order">
        <div class="order-chair">${icon('chair')}<b>${b.code}</b></div>
        <div class="order-copy"><strong>${b.date}　${b.start} – ${b.end}</strong>
        <small>#${b.id} · ${escapeHTML(b.username)}${b.note?' · '+escapeHTML(b.note):''}</small></div>
        ${badge(b.status,orderStates)}<div class="order-actions">${orderActions(b)}</div></div>`).join(''):notice('暂无'+title))+'</article>';
  }).join('');
  $('#moreSeats').onclick=()=>run(null,()=>navigate('seats'));
  wireActions($('#orders'),list);
}
function setMaintenance(s){
  modal('维护座位 '+s.code,`<label>座位状态<select name="status">${options({available:'恢复开放',cleaning:'清洁中',disabled:'暂停使用'},s.status)}</select></label>
    <p class="note">有有效预约的座位不能暂停使用或清洁。</p>`,async data=>{
      await request('/seats/'+s.code,{method:'PATCH',data:Object.fromEntries(data)});
      await refreshSeats();
    },'保存状态');
}
function maintenance(){
  $('#clean').innerHTML=['A','B'].map(f=>`<article class="card sheet"><h2>${floorName(f)} · ${f} 区</h2><div class="maint">
    ${study.data.seats.filter(s=>s.floor===f).map(s=>`<button data-maint="${s.code}"><strong>${s.code}</strong>${badge(s.status)}</button>`).join('')}</div></article>`).join('');
  document.querySelectorAll('[data-maint]').forEach(b=>b.onclick=()=>setMaintenance(study.data.seats.find(s=>s.code===b.dataset.maint)));
}
function zoom(value){
  study.zoom=Math.max(75,Math.min(200,value));
  $('#zoom').textContent=study.zoom+'%';
  $('#floorCanvas').style.width=study.zoom+'%';
  $('#zoomOut').disabled=study.zoom<=75;
  $('#zoomIn').disabled=study.zoom>=200;
}
function toggleMap(){
  const big=$('#mapCard').classList.toggle('expanded');
  $('#expand').innerHTML=icon(big?'x':'expand');
  $('#expand').setAttribute('aria-label',big?'收起平面图':'展开平面图');
  zoom(100);
}
async function startStudy(){
  $('#chatShade').onclick=ui.chat.close;
  $('.brand').onclick=e=>{e.preventDefault();run(null,()=>navigate('seats'));};
  document.querySelectorAll('[data-page]').forEach(b=>b.onclick=()=>run(b,()=>navigate(b.dataset.page)));
  document.querySelectorAll('[data-assist]').forEach(b=>b.onclick=()=>signed(showAssistant));
  $('#members').onclick=()=>{closeMenu();run(null,ui.auth.manage);};
  $('#rules').onclick=()=>{
    closeMenu();
    modal('入座须知',`<p class="message">每日 08:00 – 23:00 开放，均为北京时间。<br><br>先选择日期和时段，再在平面图上点击座位。实时视图会标出今日剩余时段内的预约，指定时段可以查看该时段是否可订。<br><br>请于预约开始前 15 分钟起，在营业时间内到座签到。临时离开请保管好个人物品，结束自习时请在「我的预约」办理离座。<br><br>静音区请勿通话，离座时请带走随身物品，保持桌面整洁。</p>`);
  };
  $('#refreshSeats').onclick=()=>run($('#refreshSeats'),refreshSeats);
  $('#date').onchange=e=>{
    study.date=e.target.value;
    study.range=null;
    run(null,refreshSeats);
  };
  $('#period').onclick=()=>{if(study.data)periodDialog();};
  $('#zone').onchange=e=>{
    study.zone=e.target.value;
    if(study.data){counts();displayFloor();}
  };
  document.querySelectorAll('[data-floor]').forEach(b=>b.onclick=()=>{
    study.floor=b.dataset.floor;
    study.code=study.floor+study.code.slice(1);
    displayFloor();
  });
  $('#zoomOut').onclick=()=>zoom(study.zoom-25);
  $('#zoomIn').onclick=()=>zoom(study.zoom+25);
  $('#zoom').onclick=()=>zoom(100);
  $('#expand').onclick=toggleMap;
  window.addEventListener('keydown',e=>{
    if(e.key==='Escape'&&$('#mapCard').classList.contains('expanded')) toggleMap();
  });
  ui.token=sessionStorage.getItem(ui.auth.key)||'';
  if(ui.token) {
    try{ui.user=await request('/auth/me');}
    catch{ui.token='';sessionStorage.removeItem(ui.auth.key);}
  }
  account();
  await run(null,()=>navigate('seats'));
  setInterval(()=>{
    if(study.page==='seats'&&!document.hidden&&!$('#modal').open&&$('#chat').hidden)
      run(null,refreshSeats);
  },60000);
}
