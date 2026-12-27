'use strict';

ui.files = (() => {
  function setup() {
    const button = $('#files');
    button.hidden = !can('todo:import') && !can('todo:export');
    button.onclick = () => { closeMenu(); show() };
  }

  function download(blob, filename) {
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = filename;
    link.click();
    setTimeout(()=>URL.revokeObjectURL(url), 3000);
  }

  function show() {
    modal('导入导出',`
      ${can('todo:import') ? `<section class="transfer">
        <h3>${icon('upload')}导入待办</h3>
        <p class="note">选择 UTF-8 编码的 CSV 或 JSON 文件，最大 1 MB、每次最多 500 条。导入后将追加到现有清单。</p>
        <label class="file-input">
          <span>选择文件</span><span id="importName">尚未选择文件</span>
          <input id="importFile" type="file" accept=".csv,.json" aria-label="选择待办文件">
        </label>
        <div class="actions">
          <button id="template" type="button">下载 CSV 模板</button>
          <button id="importNow" type="button" disabled class="primary">开始导入</button>
        </div>
      </section>`:''}
      ${can('todo:export') ? `<section class="transfer">
        <h3>${icon('download')}导出待办</h3>
        <p class="note">导出当前账号的全部待办，包括已完成的记录。</p>
        <div class="pair">
          <button class="ghost" type="button" data-export="csv">${icon('file')}导出 CSV</button>
          <button class="ghost" type="button" data-export="json">${icon('file')}导出 JSON</button>
        </div>
      </section>`:''}`);

    if ($('#importFile')) {
      $('#template').onclick = () => {
        const csv = '\uFEFFtitle,description,priority,due_date,completed,category\r\n整理笔记,复习本周课程,medium,'+today()+',false,学习\r\n';
        download(new Blob([csv],{type:'text/csv;charset=utf-8'}),'拾序_导入模板.csv');
      };
      $('#importFile').onchange = event => {
        $('#importNow').disabled = !event.target.files.length;
        $('#importName').textContent = event.target.files[0]?.name || '尚未选择文件';
        $('.form-error').hidden = true;
      };
      $('#importNow').onclick = () => run($('#importNow'),async () => {
        const file = $('#importFile').files[0];
        if (!file || !/\.(csv|json)$/i.test(file.name)) throw new Error('请选择 CSV 或 JSON 文件');
        if (file.size > 1048576) throw new Error('请选择 1 MB 以内的文件');
        const data = new FormData();
        data.set('file', file);
        const result = await request('/import',{method:'POST',data});
        $('#modal').close();
        ui.order = 'new';
        changeView('all');
        await reload();
        toast(`成功导入 ${result.count} 条待办`);
      });
    }
    document.querySelectorAll('[data-export]').forEach(b => b.onclick = () => run(b, async () => {
      const format = b.dataset.export;
      const blob = await request('/export?format='+format,{file:true});
      download(blob,`拾序待办_${today()}.${format}`);
      $('.form-error').hidden = true;
    }));
  }
  return {setup};
})();
