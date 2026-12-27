'use strict';

ui.auth = (() => {
  const key = 'hi-study.session';
  const permissions = {
    'todo:read':'查看计划', 'todo:create':'新增计划', 'todo:update':'修改计划',
    'todo:delete':'删除计划', 'todo:import':'导入数据', 'todo:export':'导出数据', 'ai:use':'使用 AI 助手',
  };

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
  return {key, reset:()=>signOutLocal(), manage};
})();
