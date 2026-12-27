'use strict';

ui.chat = (() => {
  const names = {auto:'自动选择', cloud:'云端模型', ollama:'本地 Ollama', rules:'中文规则'};
  let status = {rules:{available:true,model:names.rules}}, attachment = null, confirmation = '', busy = false;

  function setup() {
    const chat = $('#chat');
    const enabled = can('ai:use');
    chat.hidden = true;
    chat.innerHTML = '';
    if (!enabled) return;
    attachment = null;
    confirmation = '';
    busy = false;
    chat.innerHTML = `
      <div class="panel-head">
        <span class="assistant-mark">${icon('sparkle')}</span><h2>自习助手</h2>
        <div class="actions">
          <select id="provider" aria-label="选择模型">${options(names,'auto')}</select>
          <button class="icon" id="clearChat" title="清空对话" aria-label="清空对话">${icon('delete')}</button>
          <button class="icon" id="closeChat" aria-label="收起助手">${icon('x')}</button>
        </div>
      </div>
      <div id="history" role="log" aria-label="会话消息"></div>
      <div id="chosen" hidden></div>
      <form id="composer">
        <textarea id="message" aria-label="发送给 自习助手" rows="2" maxlength="1000" placeholder="查空位、预约座位或导入学习计划…"></textarea>
        <div>
          ${ui.files ? `<button type="button" id="attach" aria-label="上传附件" class="icon" title="添加 TXT、MD、CSV 或 JSON 文件">${icon('clip')}</button>
          <input id="chatFile" type="file" accept=".txt,.md,.csv,.json" hidden>` : ''}
          <span>Enter 发送</span>
          <button id="send" class="primary icon" aria-label="发送" title="发送">${icon('send')}</button>
        </div>
      </form>
      <small id="modelHint">自动模式优先使用已配置的云端模型</small>`;
    $('#closeChat').onclick = close;
    $('#clearChat').onclick = () => {
      $('#message').value = '';
      resetFile();
      welcome();
    };
    $('#provider').onchange = showProvider;
    $('#message').onkeydown = event => {
      if (event.key==='Enter' && !event.shiftKey && !event.isComposing) {
        event.preventDefault();
        $('#composer').requestSubmit();
      }
    };
    $('#composer').onsubmit = event => {
      event.preventDefault();
      send();
    };
    if ($('#attach')) {
      $('#attach').onclick = () => $('#chatFile').click();
      $('#chatFile').onchange = () => {
        const selected = $('#chatFile').files[0];
        if (!selected) return;
        resetFile();
        if (!/\.(txt|md|csv|json)$/i.test(selected.name) || selected.size>1048576) {
          toast('请选择 1 MB 以内的 TXT、MD、CSV 或 JSON 文件',true);
          return;
        }
        attachment = selected;
        $('#chosen').hidden = false;
        $('#chosen').innerHTML = `<div>${icon('file')}<span>${escapeHTML(selected.name)}</span>
          <button class="icon" aria-label="移除附件">${icon('x')}</button></div>
          <div><button data-suggestion>分析附件</button>${can('todo:import')?'<button data-suggestion>提取任务并批量导入</button>':''}</div>`;
        $('#chosen .icon').onclick = resetFile;
        if (!$('#message').value.trim()) $('#chosen [data-suggestion]:last-child').click();
      };
    }
    chat.onclick = event => {
      const button = event.target.closest('[data-suggestion]');
      if (!button || busy) return;
      $('#message').value = button.dataset.suggestion || button.textContent.trim();
      $('#message').focus();
    };
    welcome();
    refreshStatus();
  }
  function close() { $('#chatShade').hidden = $('#chat').hidden = true; }
  function resetFile() {
    attachment = null;
    $('#chosen').hidden = true;
    $('#chosen').innerHTML = '';
    if ($('#chatFile')) $('#chatFile').value = '';
  }
  async function refreshStatus() {
    const select = $('#provider');
    if (!select) return;
    try {
      const data = await request('/ai/status');
      if (!select.isConnected) return;
      status = data.providers;
      for (const [provider,info] of Object.entries(status)) {
        const option = select.querySelector(`option[value="${provider}"]`);
        if (!option) continue;
        option.textContent = names[provider] + (info.available ? '' : '（未就绪）');
        option.title = info.model;
      }
      showProvider();
    } catch {
      if (select.isConnected) $('#modelHint').textContent = '暂时无法获取模型状态';
    }
  }
  function showProvider() {
    const provider = $('#provider').value;
    const hintBox = $('#modelHint');
    if (provider==='auto' && !status.cloud) {
      hintBox.textContent = '自动模式优先使用已配置的云端模型';
      return;
    }
    const actual = provider==='auto' ? (status.cloud?.available?'cloud':status.ollama?.available?'ollama':'rules') : provider;
    const model = status[actual];
    let hint = !model ? '正在检查模型状态…' : model.available ? model.model : names[actual]+'当前不可用';
    if (actual==='cloud') hint += ' · 消息和附件将发送至云端';
    if (actual==='rules') hint += ' · 不调用大模型';
    if (actual==='ollama' && model?.available) hint = 'Ollama · '+hint;
    $('#modelHint').textContent = hint;
  }
  function welcome() {
    confirmation = '';
    const examples = [
      ['search','现在有哪些空位'], ['chair','预约明天14:00到16:00 A-03'],
      ['date','我的预约'],['book','新增 明天背英语单词']
    ];
    $('#history').innerHTML = `<section class="welcome">
      <div class="flight">
        <svg viewBox="0 0 240 92" aria-hidden="true">
          <defs><linearGradient id="fold" x2=".9" y2="1"><stop stop-color="#e2d5ff"/><stop offset="1" stop-color="#a98af1"/></linearGradient></defs>
          <ellipse cx="130" cy="80" rx="31" ry="4" fill="#d9ceff" opacity=".52"/>
          <path d="M21 68C80 89 83 42 63 49Q43 56 61 69T114 50" fill="none" stroke="#bb9fef" stroke-width="1.7" stroke-dasharray="4 4"/>
          <path d="m88 35 85-27-39 60-18-21z" fill="url(#fold)"/>
          <path d="m116 47 57-39-48 44-8 14z" fill="#8e6eda"/>
          <path d="m117 66 8-14 5 6z" fill="#6546b0"/>
          <path d="m88 35 85-27-57 39z" fill="#c9b6ff"/>
          <path d="M181 40q0 9-9 10 9 1 9 10 1-9 9-10-8-1-9-10M75 16q0 6-6 7 6 1 6 7 1-6 7-7-6-1-7-7" fill="#b396f2"/>
          <circle cx="199" cy="28" r="3.5" fill="#f7c584"/><circle cx="42" cy="39" r="3" fill="#c3d3fb"/>
        </svg>
      </div>
      <h3>你好，我是自习助手</h3>
      <p>帮你查空位、安排预约，也能从附件中提取学习任务。</p>
      <div class="examples">
        ${examples.map(([i,label,prompt]) => `<button data-suggestion="${prompt||label}">${icon(i)}${label}${icon('right')}</button>`).join('')}
      </div>
    </section>`;
  }
  function bubble(kind, message) {
    const history = $('#history');
    history.querySelector('.welcome')?.remove();
    const line = document.createElement('div');
    line.className = 'bubble '+kind;
    line.textContent = message;
    history.append(line);
    history.scrollTop = history.scrollHeight;
    return line;
  }
  function cancel() {
    confirmation = '';
    $('#confirmActions')?.remove();
  }
  function renderResult(data) {
    const line = bubble('assistant',data.reply);
    if (data.todos?.length) {
      const items = document.createElement('ul');
      items.innerHTML = data.todos.map(task => {
        const meta = [task.completed?'已完成':'未完成', task.due_date,
          data.confirm_token && task.priority && priorities[task.priority]+'优先级',
          data.confirm_token && task.category].filter(Boolean);
        return `<li>
          ${task.id?`<b>#${Number(task.id)}</b>`:''} ${escapeHTML(task.title)}
          <small>${escapeHTML(meta.join(' · '))}</small>
        </li>`;
      }).join('');
      line.append(items);
    }
    if (data.action==='availability' && data.seats?.length) {
      const links=document.createElement('div');
      links.className='seat-jumps';
      data.seats.slice(0,8).forEach(code=>{
        const jump=document.createElement('button');
        jump.textContent=code;
        jump.onclick=()=>{close(); jumpToSeat(code,data);};
        links.append(jump);
      });
      line.append(links);
    }
    if (data.confirm_token) {
      confirmation = data.confirm_token;
      line.insertAdjacentHTML('beforeend',`<div id="confirmActions">
        <button class="ghost">取消</button>
        <button class="primary">${escapeHTML(data.confirm_label || (data.action==='delete'?'确认删除':'确认导入'))}</button></div>`);
      $('#confirmActions .ghost').onclick = () => {cancel();bubble('assistant','已取消操作。')};
      $('#confirmActions .primary').onclick = () => send(true);
    }
    const hint = document.createElement('small');
    hint.className = 'meta';
    hint.textContent = [...new Set([names[data.provider] || data.provider, data.model].filter(Boolean))].join(' · ');
    line.append(hint);
    $('#history').scrollTop = $('#history').scrollHeight;
  }
  function setBusy(value) {
    busy = value;
    $('#chat').querySelectorAll('input,button,textarea,select').forEach(e => {
      if (e.id!=='closeChat') e.disabled = value;
    });
  }
  async function send(confirm=false) {
    if (busy || (confirm && !confirmation)) return;
    const text = confirm?'确认':$('#message').value.trim();
    if (!text) return toast('请先输入指令', true);
    const data = new FormData();
    data.set('message', text);
    data.set('provider', $('#provider').value);
    if (confirm) data.set('confirm_token', confirmation);
    else if (attachment) data.set('file',attachment);
    cancel();
    bubble('you',text + (!confirm && attachment ? '\n附件 · '+attachment.name : ''));
    const loading = bubble('assistant thinking','正在处理…');
    setBusy(true);
    try {
      const response = await request('/study-chat',{method:'POST',data});
      if (!loading.isConnected) return;
      loading.remove();
      renderResult(response);
      if (!confirm) {
        $('#message').value = '';
        resetFile();
      }
      if (!response.confirm_token) {
        if (['create','import'].includes(response.action)) {
          ui.order = 'new';
          changeView('all');
        }
        await run(null,refreshAfterChat);
      }
    } catch (error) {
      if (loading.isConnected) {
        loading.remove();
        bubble('assistant error',error.message);
      }
    } finally {
      if (ui.user || !ui.auth) setBusy(false);
    }
  }
  return {setup,close,refreshStatus};
})();
