'use strict';

const $ = s => document.querySelector(s);
const icons = {
  menu: 'M3 6h18M3 12h18M3 18h18',
  plus: 'M5 12h14M12 5v14', x: 'M6 6l12 12M18 6 6 18',
  right: 'm9 5 7 7-7 7', left: 'm15 5-7 7 7 7', down: 'm5 9 7 7 7-7',
  refresh: 'M20 9A8.5 8.5 0 1 0 20 16M20 4v5h-5',
  search: 'M17 10a7 7 0 1 0-14 0 7 7 0 1 0 14 0ZM15 15l6 6',
  check: 'm4 12 5 5L20 6', circle: 'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0',
  done: 'M21 12a9 9 0 1 1-5-8m-8 7 4 4L22 5',
  clock: 'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 7v5l3 2',
  list: 'M10 5h11M10 12h11M10 19h11M3 4l1 1 2-2M3 11l1 1 2-2M3 18l1 1 2-2',
  clipboard: 'M9 5H6a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7a2 2 0 0 0-2-2h-3M9 3h6v4H9zM8 12h8M8 16h5',
  date: 'M5 5h14a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2ZM7 3v4m10-4v4M3 10h18M7 14h2m3 0h1m3 0h1M7 17h2m3 0h1',
  sun: 'M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1 1m12 12 1 1M5 19l1-1M18 6l1-1',
  flag: 'M5 22V4m0 11c7-6 7 3 15-2V3C12 8 12-1 5 5',
  users: 'M15 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0ZM3 21v-2a6 5 0 0 1 6-5h4a6 5 0 0 1 6 5v2M18 4a4 4 0 0 1 0 6m1 4q3 1 3 5',
  user: 'M16 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0ZM4 21v-2a6 5 0 0 1 6-5h4a6 5 0 0 1 6 5v2Z',
  lock: 'M5 10h14v11H5ZM8 10V7a4 4 0 0 1 8 0v3M12 14v3',
  eye: 'M2 12q10-15 20 0-10 15-20 0ZM15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
  hide: 'M3 3l18 18M5 6q-2 1-3 6 6 9 14 6m3-2 3-4Q18 3 10 5M10 10a3 3 0 0 0 4 4',
  folder: 'M3 6a2 2 0 0 1 2-2h5l2 3h7a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2ZM3 10h18',
  logout: 'M10 4H5a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h5m-1-8h13m-5-5 5 5-5 5',
  sort: 'M6 3v18m-4-4 4 4 4-4m2-12h10m-10 6h7m-7 6h4',
  filter: 'M3 7h5m5 0h8M3 17h9m5 0h4M13 7a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0ZM17 17a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0Z',
  edit: 'M13 5H5a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-8M9 15l1-4 9-9 3 3-9 9Z',
  delete: 'M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7m4-7v7',
  sparkle: 'M10 3Q9 12 2 13q7 1 8 9 1-8 8-9-7-1-8-10ZM19 2v6m-3-3h6m-3 12v4m-2-2h4',
  send: 'm3 10 18-7-7 18-3-8ZM11 13 21 3',
  file: 'M14 2H5v20h14V7ZM14 2v6h5M8 12h8m-8 4h6',
  clip: 'm20 12-8 8a6 6 0 0 1-8-8l9-9a4 4 0 0 1 6 6l-9 9a2.1 2.1 0 0 1-3-3l8-8',
  upload: 'M4 16v5h16v-5M12 16V3M7 8l5-5 5 5',
  download: 'M4 16v5h16v-5M12 3v13m-5-5 5 5 5-5',
};
const icon = name => `<svg class="glyph" viewBox="0 0 24 24" aria-hidden="true"><path d="${icons[name]}"/></svg>`;
const escapeHTML = value => String(value ?? '').replace(/[&<>"']/g, c =>
  ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'})[c]);
const isoDay = date => [date.getFullYear(), date.getMonth()+1, date.getDate()]
  .map(n => String(n).padStart(2, '0')).join('-');
const today = () => isoDay(new Date());
const priorities = {high:'高', medium:'中', low:'低'};
const roles = {admin:'管理员', member:'普通用户', viewer:'访客'};
const options = (values, active) => Object.entries(values).map(([id, text]) =>
  `<option value="${escapeHTML(id)}" ${id===active?'selected':''}>${escapeHTML(text)}</option>`).join('');

const ui = {
  user: null, todos: [], token: '', session: 0, view: 'all', page: 1,
  due: '', category: '', priority: '', order: 'new', month: new Date(),
};
const can = permission => !ui.auth || !!ui.user?.permissions.includes(permission);
let toastTimer;
function toast(message, error=false) {
  if ($('#modal').open) {
    const warning = $('#modal .form-error');
    warning.classList.toggle('success', !error);
    warning.textContent = message;
    warning.hidden = false;
    warning.scrollIntoView({block:'nearest'});
    return;
  }
  const box = $('#toast');
  box.hidden = false;
  box.classList.toggle('error', error);
  box.textContent = message;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => box.hidden = true, error ? 5000 : 2600);
}

// All same-origin API requests share the current session. Never reuse a stale response after logout.
async function request(path, {method='GET', data, file=false}={}) {
  const session = ui.session;
  const headers = {};
  if (ui.token) headers.Authorization = 'Bearer ' + ui.token;
  const init = {method, headers, cache:'no-store'};
  if (data instanceof FormData) init.body = data;
  else if (data !== undefined) {
    init.body = JSON.stringify(data);
    headers['Content-Type'] = 'application/json';
  }
  let response;
  try {
    response = await fetch('/api' + path, init);
  } catch {
    throw new Error('网络连接失败，请检查服务后重试');
  }
  if (session !== ui.session) throw new Error('会话已切换');
  if (!response.ok) {
    const {detail} = await response.json().catch(() => ({}));
    if (response.status===401 && ui.token) {
      ui.auth?.reset();
      toast('会话已过期，请重新登录',true);
    }
    throw new Error((Array.isArray(detail) ? detail[0]?.msg : detail) || '请求失败，请稍后重试');
  }
  if (file) return response.blob();
  return response.status===204 ? null : response.json();
}

async function run(button, action) {
  if (button?.disabled) return;
  const session = ui.session;
  if (button) button.disabled = true;
  try {
    await action();
  } catch (error) {
    if (ui.session === session) toast(error.message, true);
  } finally {
    if (button) button.disabled = false;
  }
}

function modal(title, html, onSubmit, submitText='保存', cls='') {
  const dialog = $('#modal');
  if (dialog.open) dialog.close();
  dialog.className = cls;
  dialog.innerHTML = `
    <div class="dialog-head"><h2 id="modalTitle">${escapeHTML(title)}</h2>
    <button class="icon" data-close aria-label="关闭">${icon('x')}</button></div>
    <div class="form-error" role="alert" hidden></div><form id="dialogForm">
      <div class="dialog-body">${html}</div>
      ${onSubmit ? `<div class="dialog-actions"><button type="button" data-close class="ghost">取消</button>
      <button class="primary" type="submit">${escapeHTML(submitText)}</button></div>` : ''}
    </form>`;
  dialog.querySelectorAll('[data-close]').forEach(b => b.onclick = () => dialog.close());
  const form = $('#dialogForm');
  form.onsubmit = event => {
    event.preventDefault();
    if (onSubmit) run(form.querySelector('[type="submit"]'), async () => {
      const result = await onSubmit(new FormData(form));
      if (result !== false && form.isConnected) dialog.close();
    });
  };
  dialog.showModal();
}

function resetFilters() {
  ui.due = ui.category = ui.priority = '';
  ui.page = 1;
  $('#search').value = '';
}

function changeView(view, due='') {
  ui.view = view;
  resetFilters();
  ui.due = due;
  closeMenu();
  render();
}

const views = {
  all: ['全部待办','list',() => true],
  today: ['今日待办','sun',t => !t.completed && t.due_date === today()],
  high: ['高优先级','flag',t => !t.completed && t.priority==='high'],
  done: ['已完成','done',t => t.completed],
  pending: ['未完成','clock',t => !t.completed],
  late: ['已逾期','date',t => !t.completed && t.due_date && t.due_date < today()],
};
function renderOverview() {
  const counts = Object.fromEntries(Object.entries(views).map(([name,[,,matches]]) =>
    [name,ui.todos.filter(matches).length]));
  $('#today').textContent = new Date().toLocaleDateString('zh-CN',
    {year:'numeric',month:'long',day:'numeric',weekday:'long'}).replace('星期','　星期');
  $('#views').innerHTML = ['all','today','high','done'].map(key => `
    <button data-view="${key}" aria-current="${ui.view === key}">
      ${icon(views[key][1])}${views[key][0]}<small>${counts[key]}</small>
    </button>`).join('');
  $('#metrics').innerHTML = ['all','pending','done','late'].map((key,i) => `
    <button class="metric ${key}" data-view="${key}" aria-pressed="${ui.view===key}">
      <span class="metric-icon">${icon(['clipboard','clock','done','date'][i])}</span>
      <span><span>${i===0?'待办总数':views[key][0]}</span>
      <b>${counts[key]}</b></span>
    </button>`).join('');
  document.querySelectorAll('[data-view]').forEach(b => b.onclick = () => changeView(b.dataset.view));
}

function renderCalendar() {
  const year = ui.month.getFullYear(), month = ui.month.getMonth();
  const start = (new Date(year, month, 1).getDay()+6)%7;
  const length = new Date(year, month+1, 0).getDate();
  const pending = new Set(ui.todos.filter(t => !t.completed).map(t => t.due_date));
  let html = `<div class="month"><strong>${year} 年 ${month+1} 月</strong>
    <button class="icon" aria-label="上个月" data-offset="-1">${icon('left')}</button>
    <button class="icon" aria-label="下个月" data-offset="1">${icon('right')}</button></div>
    <div class="dates">${[...'一二三四五六日'].map(d => `<span>${d}</span>`).join('')}
    ${'<span></span>'.repeat(start)}`;
  for (let day=1; day<=length; day++) {
    const date = isoDay(new Date(year, month, day));
    html += `<button data-day="${date}" class="${date===today()?'today ':''}${pending.has(date)?'has-item':''}"
      title="截止于 ${date}" aria-pressed="${ui.due===date}">${day}</button>`;
  }
  $('#calendar').innerHTML = html + '</div>';
  document.querySelectorAll('[data-offset]').forEach(b => b.onclick = () => {
    ui.month = new Date(year, month + Number(b.dataset.offset), 1);
    renderCalendar();
  });
  document.querySelectorAll('[data-day]').forEach(b => b.onclick = () =>
    changeView('all', ui.due === b.dataset.day ? '' : b.dataset.day));
}

const orderLabels = {new:'最新添加', date:'截止日期从早到晚', priority:'优先级从高到低', oldest:'最早添加'};
const sorters = {
  new:(a,b)=>b.id-a.id, oldest:(a,b)=>a.id-b.id,
  date:(a,b)=>(a.due_date||'9999').localeCompare(b.due_date||'9999'),
  priority:(a,b)=>Object.keys(priorities).indexOf(a.priority)-Object.keys(priorities).indexOf(b.priority),
};
function filtered() {
  const q = $('#search').value.trim().toLowerCase();
  return ui.todos.filter(t =>
    views[ui.view][2](t)
    && (!ui.due || t.due_date===ui.due)
    && (!ui.priority || t.priority===ui.priority)
    && (!ui.category || t.category===ui.category)
    && (!q || (q.startsWith('#') ? '#'+t.id === q :
      [t.title,t.description,t.category].join(' ').toLowerCase().includes(q)))
  ).sort(sorters[ui.order]);
}

function row(t) {
  const due = t.due_date;
  const late = !!due && !t.completed && due < today();
  const date = !due ? '未设置' : due===today() ? '今天' : due.startsWith(today().slice(0,4)) ?
    `${Number(due.slice(5,7))} 月 ${Number(due.slice(8))} 日` : due;
  return `<article class="row ${t.completed?'finished':''}" data-id="${Number(t.id)}">
    <div class="task">
      <input type="checkbox" aria-label="完成待办 #${Number(t.id)}" ${t.completed?'checked':''} ${can('todo:update')?'':'disabled'}>
      <button class="item-detail" title="${escapeHTML(t.title)}">
        <strong>${escapeHTML(t.title)}</strong>
        <span><em>${escapeHTML(t.category)}</em><small>#${Number(t.id)}</small></span>
      </button>
    </div>
    <span class="priority ${t.priority in priorities?t.priority:'low'}">${icon('flag')}${priorities[t.priority]}</span>
    <span class="deadline ${late?'overdue':''}" title="${escapeHTML(due)}">${due?icon('date'):''}${escapeHTML(date)}</span>
    <div class="item-actions">
      <button class="icon edit" title="${can('todo:update')?'编辑':'查看'}待办" aria-label="${can('todo:update')?'编辑':'查看'}待办 #${Number(t.id)}">${icon(can('todo:update')?'edit':'eye')}</button>
      ${can('todo:delete') ? `<button class="icon remove" title="删除待办" aria-label="删除待办 #${Number(t.id)}">${icon('delete')}</button>`:''}
    </div>
  </article>`;
}

function pageSize() {
  if (window.innerWidth < 1120) return 8;
  const height = parseFloat(getComputedStyle($('#rows')).getPropertyValue('--row-height'));
  return Math.max(3, Math.floor(($('#rows').clientHeight+0.5) / height));
}

function renderList() {
  const data = filtered();
  $('#listLabel').textContent = views[ui.view][0];
  $('#amount').textContent = data.length;
  const active = {due:ui.due, category:ui.category,
    priority:ui.priority && priorities[ui.priority]+'优先级', order:ui.order!=='new' && orderLabels[ui.order]};
  $('#chips').innerHTML = Object.entries(active).filter(([,v])=>v).map(([key,value]) =>
    `<button data-remove="${key}">${escapeHTML(value)} ${icon('x')}</button>`).join('');
  $('#chips').hidden = !$('#chips').children.length;
  const size = pageSize();
  ui.size = size;
  const pages = Math.max(1,Math.ceil(data.length/size));
  ui.page = Math.max(1, Math.min(pages, ui.page));
  const start = (ui.page-1)*size;
  document.querySelectorAll('[data-remove]').forEach(b => b.onclick = () => {
    ui[b.dataset.remove] = b.dataset.remove==='order'?'new':'';
    ui.page = 1;
    render();
  });
  const empty = ui.todos.length===0 && ui.view==='all' && !$('#search').value && $('#chips').hidden;
  $('#rows').innerHTML = data.slice(start,start+size).map(row).join('') || `
    <div class="empty">
      ${icon(empty?'clipboard':'search')}<h3>${!can('todo:read')?'当前角色没有查看权限':empty?'清单还是空的':'没有匹配的待办'}</h3>
      ${can('todo:read') && (!empty || can('todo:create'))?`<button class="ghost" id="emptyAction">${empty?'添加第一条待办':'查看全部待办'}</button>`:''}
    </div>`;
  if ($('#emptyAction')) $('#emptyAction').onclick = () => empty ? edit() : changeView('all');
  $('#paging').innerHTML = `<span>共 ${data.length} 条待办</span>
    <button class="icon" aria-label="上一页" ${ui.page===1?'disabled':''}>${icon('left')}</button>
    <span>${ui.page} / ${pages}</span>
    <button class="icon" aria-label="下一页" ${ui.page===pages?'disabled':''}>${icon('right')}</button>`;
  $('#paging').querySelectorAll('button').forEach((b,i) => b.onclick = () => {
    ui.page += i===0?-1:1;
    renderList();
    $('#rows').scrollTop = 0;
  });
}

function render() {
  renderOverview();
  renderCalendar();
  renderList();
}
let revision = 0;
async function reload() {
  const id = ++revision;
  const data = can('todo:read') ? await request('/todos') : [];
  if (revision!==id) return;
  ui.todos = data;
  render();
}
function categories() {
  return Array.from(new Set(ui.todos.map(t => t.category).filter(Boolean)));
}
function openFilters() {
  modal('筛选待办', `
    <label>优先级<select name="priority">${options({'':'全部优先级',...priorities},ui.priority)}</select></label>
    <label>分类<select name="category">${options(Object.fromEntries(['',...categories()].map(c => [c,c||'全部分类'])),ui.category)}</select></label>
    <label>截止日期<input type="date" name="due" value="${escapeHTML(ui.due)}"></label>`, data => {
      Object.assign(ui, Object.fromEntries(data), {page:1});
      render();
    },'应用筛选');
}
function edit(t) {
  const readonly = t && !can('todo:update');
  const cats = new Set(['个人','学习','工作',...categories()]);
  modal(t ? (readonly?'待办详情':'编辑待办')+' #'+t.id : '新建待办', `
    <fieldset ${readonly?'disabled':''}>
      <label>标题<input name="title" maxlength="120" required autofocus placeholder="接下来要做什么？" value="${escapeHTML(t?.title)}"></label>
      <label>描述<textarea name="description" rows="3" maxlength="2000" placeholder="添加任务细节（可选）">${escapeHTML(t?.description)}</textarea></label>
      <div class="pair">
        <label>分类<input name="category" list="categories" maxlength="24" value="${escapeHTML(t?.category || '个人')}"></label>
        <datalist id="categories">${[...cats].map(c=>`<option value="${escapeHTML(c)}"></option>`).join('')}</datalist>
        <label>优先级<select name="priority">${options(priorities,t?.priority || 'medium')}</select></label>
      </div>
      <label>截止日期<input type="date" name="due_date" value="${escapeHTML(t ? t.due_date : ui.due || (ui.view==='today'?today():''))}"></label>
      ${t?`<label class="toggle"><input type="checkbox" name="completed" ${t.completed?'checked':''}>已完成</label>`:''}
    </fieldset>`, readonly?null: async data => {
      const body = Object.fromEntries(data);
      body.title = body.title.trim();
      if (!body.title) throw new Error('请填写待办标题');
      body.category = body.category.trim() || '个人';
      body.due_date ||= null;
      if (t) body.completed = data.has('completed');
      await request(t?'/todos/'+t.id:'/todos', {method:t?'PATCH':'POST', data:body});
      $('#modal').close();
      if (!t) {
        ui.order = 'new';
        changeView('all');
      }
      await reload();
      toast(t?'已保存修改':'已新建待办');
    },t?'保存修改':'创建待办');
}

function removeTask(t) {
  modal('删除待办', `<p class="message">确定要删除「${escapeHTML(t.title)}」吗？删除后无法恢复。</p>`, async () => {
    await request('/todos/'+t.id, {method:'DELETE'});
    $('#modal').close();
    await reload();
    toast('已删除待办');
  },'确认删除','danger');
}

function closeMenu() {
  $('#workspace').classList.remove('menu-open');
  $('#shade').hidden = true;
}
async function enterWorkspace() {
  ui.month = new Date();
  ui.order = 'new';
  ui.todos = [];
  $('#new').hidden = !can('todo:create');
  ui.auth?.showUser();
  ui.files?.setup();
  $('#tools').hidden = $('#files').hidden && $('#members').hidden;
  ui.chat?.setup();
  $('#gate').hidden = true;
  $('#workspace').hidden = false;
  changeView('all');
  await run($('#refresh'), reload);
}
document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('[data-icon]').forEach(e => e.innerHTML = icon(e.dataset.icon));
  $('#openNav').onclick = () => {
    $('#workspace').classList.add('menu-open');
    $('#shade').hidden = false;
  };
  $('#closeNav').onclick = $('#shade').onclick = closeMenu;
  $('#new').onclick = () => edit();
  $('#refresh').onclick = () => run($('#refresh'), async () => {
    await ui.auth?.refresh();
    await reload();
    toast('清单已刷新');
  });
  $('#filters').onclick = openFilters;
  $('#sort').onclick = () => modal('排序方式',
    `<label>待办排序<select name="order">${options(orderLabels,ui.order)}</select></label>`,
    data => {
      ui.order = data.get('order');
      ui.page = 1;
      renderList();
    },'应用排序');
  $('#search').oninput = () => {ui.page=1;renderList()};
  new ResizeObserver(() => {
    if (!$('#workspace').hidden && ui.size!==pageSize()) renderList();
  }).observe($('#rows'));
  $('#rows').addEventListener('click', event => {
    const article = event.target.closest('.row');
    if (!article) return;
    const item = ui.todos.find(t=>t.id===Number(article.dataset.id));
    if (!item) return;
    if (event.target.closest('.item-detail,.edit')) edit(item);
    if (event.target.closest('.remove')) removeTask(item);
  });
  $('#rows').addEventListener('change', event => {
    const checkbox = event.target;
    const id = checkbox.closest('.row').dataset.id;
    run(checkbox, async () => {
      try {
        await request('/todos/'+id, {method:'PATCH',data:{completed:checkbox.checked}});
        await reload();
      } catch (error) {
        checkbox.checked = !checkbox.checked;
        throw error;
      }
    });
  });
  window.addEventListener('keydown', event => {
    if ($('#workspace').hidden || $('#modal').open) return;
    if (event.key==='Escape') {
      closeMenu();
      ui.chat?.close();
    }
    if (event.key==='/' && !event.target.closest('input,select,textarea')) {
      event.preventDefault();
      $('#search').focus();
    }
  });
  if (ui.auth) ui.auth.init();
  else enterWorkspace();
});

