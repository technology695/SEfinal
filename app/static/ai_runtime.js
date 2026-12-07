/* AI 本地运行时（Ollama）前端组件：状态检测、一键安装、进度轮询。
 * 暴露 window.AIRuntime.renderInstall(el, retry, status)
 */
(function () {
  var STATUS_URL = '/api/agent/runtime/status';
  var PROVISION_URL = '/api/agent/runtime/provision';
  var BUSY = ['checking', 'downloading', 'installing', 'starting', 'pulling_model'];
  var pollTimer = null;

  function esc(s) {
    var d = document.createElement('div');
    d.textContent = s == null ? '' : String(s);
    return d.innerHTML;
  }

  async function getStatus() {
    try {
      var r = await fetch(STATUS_URL, { cache: 'no-store' });
      if (!r.ok) return null;
      return await r.json();
    } catch (e) {
      return null;
    }
  }

  function isBusy(st) {
    return !!(st && BUSY.indexOf(st.status) !== -1);
  }

  function bar(st) {
    if (!isBusy(st)) return '';
    var p = st.progress;
    if (p == null) {
      return '<div class="progress mt-2" style="height:8px"><div class="progress-bar progress-bar-striped progress-bar-animated" style="width:100%"></div></div>';
    }
    return '<div class="progress mt-2" style="height:8px"><div class="progress-bar progress-bar-striped progress-bar-animated" style="width:' +
      Math.max(2, Math.min(100, p)) + '%"></div></div>';
  }

  function html(st) {
    if (!st) {
      return '<div class="alert alert-warning mb-0">无法读取 AI 组件状态，请稍后重试。</div>';
    }
    if (st.ready) {
      return '<div class="alert alert-success mb-0">✅ AI 服务已就绪。</div>' +
        '<button class="btn btn-sm btn-primary mt-2" type="button" data-act="retry">重试</button>';
    }
    if (st.install_supported === false) {
      return '<div class="alert alert-danger mb-0">' +
        '<div class="fw-semibold">AI 服务配置不可用</div>' +
        '<div class="small mt-1">' + esc(st.error || st.message || '请联系管理员配置 AI 服务。') + '</div>' +
        '</div>';
    }
    if (isBusy(st)) {
      return '<div class="alert alert-info mb-0">' +
        '<div class="fw-semibold">正在准备 AI 组件，请勿关闭程序</div>' +
        '<div class="small mt-1">' + esc(st.message || '处理中…') + '</div>' + bar(st) +
        '<div class="small text-muted mt-1">安装期间其它功能不受影响，可稍后再来。</div>' +
        '</div>';
    }
    var failed = st.status === 'failed';
    var head = failed ? '安装失败' : 'AI 功能需要「本地模型组件」';
    var detail = failed
      ? esc(st.error || '未知错误')
      : (st.server_up
        ? '检测到 Ollama，但模型尚未下载（约 1GB）。点击下方按钮自动下载，无需手动配置。'
        : '本机未检测到 Ollama 或模型。点击下方按钮后程序会自动下载并安装（需联网，约 2.8GB，首次约 10~40 分钟）。');
    return '<div class="alert ' + (failed ? 'alert-danger' : 'alert-warning') + ' mb-0">' +
      '<div class="fw-semibold">' + head + '</div>' +
      '<div class="small mt-1">' + detail + '</div>' +
      '</div>' +
      '<button class="btn btn-sm btn-primary mt-2" type="button" data-act="install">' +
      (failed ? '重新安装 / 重试' : '一键安装 AI 组件') + '</button>';
  }

  function stopPoll() {
    if (pollTimer) { clearInterval(pollTimer); pollTimer = null; }
  }

  function startPoll(el, retry) {
    stopPoll();
    pollTimer = setInterval(async function () {
      var st = await getStatus();
      render(el, retry, st);
      if (!st || st.ready || st.status === 'failed') stopPoll();
    }, 1500);
  }

  function render(el, retry, st) {
    if (!el) return;
    el.innerHTML = html(st);
    var btn = el.querySelector('[data-act="install"]');
    if (btn) {
      btn.addEventListener('click', async function () {
        if (!confirm('将自动下载并安装本地 AI 组件（Ollama + 模型，约 2.8GB，需要联网）。是否继续？')) return;
        btn.disabled = true;
        btn.textContent = '正在启动安装…';
        try {
          await fetch(PROVISION_URL, { method: 'POST' });
        } catch (e) { /* 状态轮询会显示结果 */ }
        startPoll(el, retry);
      });
    }
    var retryBtn = el.querySelector('[data-act="retry"]');
    if (retryBtn) {
      retryBtn.addEventListener('click', function () {
        if (typeof retry === 'function') retry();
      });
    }
  }

  window.AIRuntime = {
    getStatus: getStatus,
    isBusy: isBusy,
    /* el: 容器；retry: 就绪后点击「重试」的回调；st: 可选的已知状态（不传会自动查询） */
    renderInstall: function (el, retry, st) {
      if (!el) return;
      if (st) { render(el, retry, st); if (isBusy(st)) startPoll(el, retry); return; }
      render(el, retry, { ready: false, status: 'idle', server_up: false });
      getStatus().then(function (s) {
        render(el, retry, s);
        if (isBusy(s)) startPoll(el, retry);
      });
    },
    notReady: function (data) {
      return !!(data && data.ai_status && !data.ai_status.ready);
    }
  };
})();
