'use strict';

ui.auth = (() => {
  const key = 'shixu.session';
  const permissions = {
    'todo:read':'查看待办', 'todo:create':'新增待办', 'todo:update':'修改待办',
    'todo:delete':'删除待办', 'todo:import':'导入数据', 'todo:export':'导出数据', 'ai:use':'使用 AI 助手',
  };

  function reset() {
    ui.session++;
    sessionStorage.removeItem(key);
    ui.token = '';
    ui.user = null;
    ui.todos = [];
    closeMenu();
    ui.chat?.close();
    $('#workspace').hidden = true;
    $('#chat').innerHTML = $('#rows').innerHTML = '';
    $('#modal').close();
    $('#modal').innerHTML = '';
    gate();
  }
  async function init() {
    ui.token = sessionStorage.getItem(key) || '';
    if (!ui.token) return gate();
    try {
      ui.user = await request('/auth/me');
      await enterWorkspace();
    } catch {
      reset();
      toast('会话已结束，请重新登录',true);
    }
  }
  function gate(register=false) {
    const section = $('#gate');
    section.hidden = false;
    section.innerHTML = `
      <div class="signin">
        <section class="scene">
          <div class="brand"><img src="/static/mark.svg" alt="">拾序</div>
          <div class="intro">
            <h1>把每一天，安排得有序。</h1>
            <p>用清单理清计划，让 AI 帮你记录待办。</p>
          </div>
        </section>
        <section class="auth">
          <div class="brand"><img src="/static/mark.svg" alt="">拾序</div>
          <form id="credentials">
            <h2>${register?'创建账号':'欢迎回来'}</h2>
            <p>${register?'注册后即可开始使用待办工作台':'登录拾序待办工作台'}</p>
            <label for="loginName">用户名</label>
            <div>${icon('user')}<input id="loginName" name="username" required autocomplete="username"
              minlength="3" maxlength="32" placeholder="${register?'3–32 个字符':'请输入用户名'}"></div>
            <label for="password">密码</label>
            <div>${icon('lock')}<input type="password" id="password" name="password" required
              autocomplete="${register?'new-password':'current-password'}" minlength="8" maxlength="128"
              placeholder="${register?'至少 8 个字符':'请输入密码'}">
              <button class="icon" type="button" id="showPassword" aria-label="显示密码">${icon('eye')}</button>
            </div>
            <small class="error" role="alert" id="authError" hidden></small>
            <button class="primary" type="submit">${register?'注册并登录':'登录'}</button>
            <footer>${register?'已有账号？':'还没有账号？'}
              <button id="switch" type="button">${register?'返回登录':'立即注册'}</button>
            </footer>
          </form>
        </section>
      </div>`;
    $('#switch').onclick = () => gate(!register);
    $('#showPassword').onclick = () => {
      const show = $('#password').type==='password';
      $('#password').type = show?'text':'password';
      $('#showPassword').innerHTML = icon(show?'hide':'eye');
      $('#showPassword').setAttribute('aria-label',show?'隐藏密码':'显示密码');
    };
    $('#credentials').onsubmit = event => {
      event.preventDefault();
      const form = event.target;
      const data = Object.fromEntries(new FormData(form));
      data.username = data.username.trim();
      $('#authError').hidden = true;
      run(form.querySelector('[type=submit]'), async () => {
        $('#switch').disabled = true;
        try {
          const {token,user} = await request('/auth/'+(register?'register':'login'), {method:'POST',data});
          ui.token = token;
          ui.user = user;
          sessionStorage.setItem(key,token);
          section.innerHTML = '';
          await enterWorkspace();
        } catch (error) {
          if (!form.isConnected) throw error;
          $('#authError').textContent = error.message;
          $('#authError').hidden = false;
          $('#switch').disabled = false;
        }
      });
    };
  }
  function showUser() {
    const {username,role} = ui.user;
    $('#username').textContent = username;
    $('#username').title = username;
    $('#avatar').textContent = username[0];
    $('#role').textContent = roles[role];
    $('.account').hidden = false;
    $('#members').hidden = !can('users:manage');
    $('#members').onclick = () => {
      closeMenu();
      run($('#members'),manage);
    };
    $('#logout').onclick = () => run($('#logout'), async () => {
      try {
        await request('/auth/logout',{method:'POST'});
      } finally {
        reset();
      }
    });
  }
  async function refresh() {
    const user = await request('/auth/me');
    if (user.role!==ui.user.role || [...user.permissions].sort().join()!==[...ui.user.permissions].sort().join()) {
      ui.user = user;
      await enterWorkspace();
    } else {
      ui.chat?.refreshStatus();
    }
  }
  async function manage() {
    const [users,grants] = await Promise.all([request('/admin/users'),request('/admin/roles')]);
    modal('角色与权限', `
      <div id="accounts">
        <h3>用户角色</h3>
        <div class="member-list">${users.map(user=>`
          <div class="member">
            <span class="avatar">${escapeHTML(user.username[0])}</span>
            <strong>${escapeHTML(user.username)}${user.id===ui.user.id?'（我）':''}</strong>
            <select aria-label="${escapeHTML(user.username)} 的角色" data-user="${Number(user.id)}" ${user.id===ui.user.id?'disabled':''}>
              ${options(roles,user.role)}
            </select>
            <button type="button" class="ghost" disabled>保存</button>
          </div>`).join('')}
        </div>
      </div>
      <div id="grants">
        <h3>角色权限</h3>
        <p class="note">查看权限始终保留。取消新增权限会同时关闭导入。保存后对该角色的所有用户生效。</p>
        <div class="pair">${['member','viewer'].map(role=>`
          <section>
            <strong>${roles[role]}</strong>
            ${Object.entries(permissions).map(([p,label])=>`
              <label class="toggle"><input type="checkbox" value="${p}" ${grants[role].includes(p)?'checked':''}>${label}</label>
            `).join('')}
            <button class="ghost" type="button" data-role="${role}">保存权限</button>
          </section>`).join('')}
        </div>
      </div>`,null,'','admin');
    document.querySelectorAll('[data-user]').forEach(select => {
      const button = select.nextElementSibling;
      const user = users.find(u=>u.id===Number(select.dataset.user));
      select.onchange = () => button.disabled = select.value===user.role;
      button.onclick = async () => {
        select.disabled = true;
        await run(button,async () => {
          await request('/admin/users/'+user.id,{method:'PATCH',data:{role:select.value}});
          user.role = select.value;
          $('.form-error').hidden = true;
          toast('已更新用户角色');
        });
        select.disabled = false;
        select.onchange();
      };
    });
    document.querySelectorAll('button[data-role]').forEach(button => {
      const group = button.parentElement;
      const create = group.querySelector('input[value="todo:create"]');
      const upload = group.querySelector('input[value="todo:import"]');
      const read = group.querySelector('input[value="todo:read"]');
      read.checked = read.disabled = true;
      create.onchange = () => {
        upload.disabled = !create.checked;
        if (upload.disabled) upload.checked = false;
      };
      create.onchange();
      button.onclick = () => run(button, async () => {
        const role = button.dataset.role;
        const selected = [...button.parentElement.querySelectorAll('input:checked')].map(e=>e.value);
        await request('/admin/roles/'+role,{method:'PUT',data:{permissions:selected}});
        $('.form-error').hidden = true;
        toast('已更新'+roles[role]+'权限');
      });
    });
  }
  return {init,reset,refresh,showUser};
})();
