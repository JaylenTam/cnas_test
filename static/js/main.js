(() => {
/* ---------- 全局状态 ---------- */
let uploadedFiles   = [];          // 待上传文件
let knowledgeRules  = [];          // 知识库规则缓存
let reportHistory   = [];          // 报告历史
let currentReport   = null;        // 当前报告内容
let currentSection  = 'upload';    // 当前功能区
let uploadedFileUrls = [];
/* ---------- 工具函数 ---------- */
const $ = id => document.getElementById(id);
const showNoti = (msg, type = 'info') => {
    const wrapper = document.createElement('div');
    wrapper.className = `alert alert-${type} alert-dismissible fade show position-fixed top-0 end-0 m-3`;
    wrapper.style.zIndex = 9999;
    wrapper.innerHTML = `${msg}<button class="btn-close" data-bs-dismiss="alert"></button>`;
    document.body.appendChild(wrapper);
    setTimeout(() => wrapper.remove(), 4000);
};

/* ---------- 初始化 ---------- */
document.addEventListener('DOMContentLoaded', () => {
    checkLogin();
    bindEvents();
    initDragDrop();
});

/* ---------- 登录 ---------- */
async function checkLogin() {
    const res = await fetch('/check_login').then(r => r.json()).catch(() => ({ logged_in: false }));
    res.logged_in ? showMain() : showLogin();
}

async function handleLogin(e) {
    e.preventDefault();
    const body = JSON.stringify({ username: $('username').value, password: $('password').value });
    const res = await fetch('/login', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body }).then(r => r.json()).catch(() => ({ success: false, message: '网络错误' }));
    res.success ? (showMain(), showNoti('登录成功', 'success')) : alert(res.message);
}

function handleLogout() {
    fetch('/logout').then(() => location.reload());
}

function showLogin() {
    $('loginSection').style.display = 'block';
    $('mainSection').style.display = 'none';
}

function showMain() {
    $('loginSection').style.display = 'none';
    $('mainSection').style.display = 'block';
    switchSection('upload');
    loadKnowledgeRules();
}

/* ---------- 导航 ---------- */
async function switchSection(sec) {
    try {
        currentSection = sec;
        document.querySelectorAll('.section-content').forEach(el => {
            el.style.display = 'none';
        });

        document.querySelectorAll('[data-section]').forEach(el => {
            el.classList.remove('active');
        });

        const sectionElement = $(sec + 'Section');
        const navElement = document.querySelector(`[data-section="${sec}"]`);

        if (sectionElement) {
            sectionElement.style.display = 'block';
        }

        if (navElement) {
            navElement.classList.add('active');
        }

        // 特殊处理：切换到报告页面时加载报告
        if (sec === 'reports') {
            setTimeout(() => loadReports(), 100);
        }
    } catch (error) {
        console.error('切换页面错误:', error);
    }
}

/* ---------- 事件绑定 ---------- */
/* ---------- 事件绑定 ---------- */
function bindEvents() {
    /* 登录/退出 */
    $('loginForm').addEventListener('submit', handleLogin);
    $('logoutBtn').addEventListener('click', handleLogout);

    /* 导航栏点击事件 - 新增 */
    document.querySelectorAll('[data-section]').forEach(link => {
        link.addEventListener('click', (e) => {
            e.preventDefault();
            const section = e.target.getAttribute('data-section');
            if (section) {
                switchSection(section);
            }
        });
    });

    /* 文件上传 */
    $('fileInput').addEventListener('change', e => handleFiles([...e.target.files]));
    $('uploadBtn').addEventListener('click', uploadFiles);
    $('clearFilesBtn').addEventListener('click', clearFiles);

    /* 知识库 */
    $('addRuleForm').addEventListener('submit', addRule);
    // 修正：使用正确的ID
    $('extractBtn').addEventListener('click', extractRulesFromDoc);
    $('uploadDocBtn').addEventListener('click', uploadDocForRuleExtraction);

    /* AI 处理 */
    $('processWithAIBtn').addEventListener('click', processWithAI);
}

/* ---------- 知识库文档上传和规则提取 ---------- */
async function uploadDocForRuleExtraction() {
    const f = $('docRuleFile').files[0];
    if (!f) return showNoti('请选择文件', 'warning');

    const fd = new FormData();
    fd.append('file', f);
    const btn = $('uploadDocBtn');
    btn.disabled = true;
    btn.innerHTML = '<i class="bi bi-hourglass-split"></i> 上传中…';

    try {
        const res = await fetch('/knowledge_base/upload_doc', {
            method: 'POST',
            body: fd
        }).then(r => r.json());

        if (res.success) {
            window.docRuleUrl = res.url; // 保存到全局变量
            $('docUploadLog').innerText = `已上传：${f.name}，可点击"开始识别规则"`;
            $('extractBtn').classList.remove('d-none');
            showNoti('文档上传成功', 'success');
        } else {
            alert('上传失败：' + (res.message || '未知错误'));
        }
    } catch (error) {
        alert('上传失败：网络错误');
    }

    btn.disabled = false;
    btn.innerHTML = '上传文档';
}

async function extractRulesFromDoc() {
    if (!window.docRuleUrl) {
        showNoti('请先上传文档', 'warning');
        return;
    }

    const btn = $('extractBtn');
    btn.disabled = true;
    btn.innerHTML = '<i class="bi bi-hourglass-split"></i> 识别中…';

    try {
        const res = await fetch('/knowledge_base/extract_from_url', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ url: window.docRuleUrl })
        }).then(r => r.json());

        if (res.success) {
            showNoti(`识别完成，共 ${res.count} 条规则已入库`, 'success');
            loadKnowledgeRules();
            // 重置状态
            window.docRuleUrl = '';
            $('extractBtn').classList.add('d-none');
            $('docUploadLog').innerText = '';
            $('docRuleFile').value = ''; // 清空文件选择
        } else {
            alert('识别失败：' + (res.message || '未知错误'));
        }
    } catch (error) {
        alert('识别失败：网络错误');
    }

    btn.disabled = false;
    btn.innerHTML = '开始识别规则';
}

// 删除原有的重复代码（文件末尾的重复事件绑定）

/* ---------- 拖拽上传 ---------- */
function initDragDrop() {
    const area = $('uploadArea');
    area.addEventListener('dragover', e => { e.preventDefault(); area.classList.add('dragover'); });
    area.addEventListener('dragleave', () => area.classList.remove('dragover'));
    area.addEventListener('drop', e => { e.preventDefault(); area.classList.remove('dragover'); handleFiles([...e.dataTransfer.files]); });
    area.addEventListener('click', () => $('fileInput').click());
}

/* ---------- 文件处理 ---------- */
function handleFiles(files) {
    uploadedFiles = files;
    displayFiles();
}

function displayFiles() {
    const list = $('fileList');
    const btn = $('uploadBtn');
    if (!uploadedFiles.length) { list.innerHTML = ''; btn.disabled = true; return; }
    let html = '<h6>已选文件</h6><ul class="list-group">';
    uploadedFiles.forEach((f, i) => {
        html += `<li class="list-group-item d-flex justify-content-between align-items-center">
          <div><i class="bi bi-file-earmark"></i> ${f.name}<br><small class="text-muted">${(f.size/1024/1024).toFixed(2)} MB</small></div>
          <button class="btn btn-sm btn-outline-danger" onclick="removeFile(${i})"><i class="bi bi-trash"></i></button>
        </li>`;
    });
    list.innerHTML = html + '</ul>';
    btn.disabled = false;
}

function removeFile(i) { uploadedFiles.splice(i, 1); displayFiles(); }
function clearFiles() { uploadedFiles = []; displayFiles(); $('fileInput').value = ''; }

/* ---------- 上传 ---------- */
async function uploadFiles() {
    if (!uploadedFiles.length) return showNoti('请先选择文件', 'warning');
    const fd = new FormData();
    uploadedFiles.forEach(f => fd.append('files', f));
    const btn = $('uploadBtn');
    btn.disabled = true; btn.innerHTML = '<i class="bi bi-hourglass-split"></i> 上传中…';
    const res = await fetch('/upload_files', { method: 'POST', body: fd })
        .then(r => r.json())
        .catch(() => ({ success: false, message: '网络错误' }));
    if (res.success) {
    showNoti(`上传成功，共 ${res.urls.length} 个文件`, 'success');
    updateFileUrls(res.urls);          // 已经存在
    clearFiles();

    /* === 新增：自动跳转到 AI 处理页 === */
    switchSection('process');
    $('processWithAIBtn').disabled = false;   // 确保按钮可用
}
    res.success ? (showNoti(`上传成功，共 ${res.urls.length} 个文件`, 'success'), updateFileUrls(res.urls), clearFiles()) : alert('上传失败：' + res.message);
    btn.disabled = false; btn.innerHTML = '上传文件';
}

function updateFileUrls(urls) {
    uploadedFileUrls = urls;          // 缓存
    const box = $('fileUrlsList');
    if (!urls.length) { box.innerHTML = '暂无文件'; return; }
    box.innerHTML = '<ul class="list-unstyled">' + urls.map(u =>
        `<li><i class="bi bi-link-45deg"></i> ${u.split('/').pop()}</li>`).join('') + '</ul>';
}

/* ---------- 知识库 ---------- */
async function loadKnowledgeRules() {
    const res = await fetch('/knowledge_base/list').then(r => r.json()).catch(() => ({ success: false, rules: [] }));
    if (res.success) { knowledgeRules = res.rules; displayRules(); }
}

function displayRules(){
  const box=$('knowledgeRulesList');
  if(!knowledgeRules.length){box.innerHTML='<p class="text-muted">暂无规则</p>';return;}
  box.innerHTML=knowledgeRules.map(r=>`
    <div class="knowledge-rule">
      <div class="d-flex justify-content-between align-items-start">
        <div class="flex-grow-1">
          <h6 id="name-${r.id}">${r.name}</h6>
          <p id="content-${r.id}">${r.content}</p>
          <small class="text-muted">创建于 ${new Date(r.created_at).toLocaleString()}</small>
        </div>
        <div class="ms-2">
          <button class="btn btn-sm btn-outline-primary" onclick="editRule(${r.id})"><i class="bi bi-pencil"></i></button>
          <button class="btn btn-sm btn-outline-danger" onclick="deleteRule(${r.id})"><i class="bi bi-trash"></i></button>
        </div>
      </div>
    </div>`).join('');
}

async function deleteRule(id){
  if(!confirm('确定删除？'))return;
  const res=await fetch(`/knowledge_base/rule/${id}`,{method:'DELETE'}).then(r=>r.json()).catch(()=>({success:false}));
  res.success?(showNoti('已删除','success'),loadKnowledgeRules()):alert('删除失败');
}
async function editRule(id){
  const nameBox=$(`name-${id}`),contentBox=$(`content-${id}`);
  const newName=prompt('规则名称',nameBox.innerText);
  if(newName===null)return;
  const newContent=prompt('规则内容',contentBox.innerText);
  if(newContent===null)return;
  const res=await fetch(`/knowledge_base/rule/${id}`,{
    method:'PUT',
    headers:{'Content-Type':'application/json'},
    body:JSON.stringify({name:newName,content:newContent})
  }).then(r=>r.json()).catch(()=>({success:false}));
  res.success?(showNoti('已修改','success'),loadKnowledgeRules()):alert('修改失败');
}

async function addRule(e) {
    e.preventDefault();
    const body = JSON.stringify({ rule_name: $('ruleName').value, rule_content: $('ruleContent').value });
    const res = await fetch('/knowledge_base/add', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body }).then(r => r.json()).catch(() => ({ success: false }));
    res.success ? (showNoti('规则已添加', 'success'), $('addRuleForm').reset(), loadKnowledgeRules()) : alert('添加失败');
}

async function extractRules() {
    const inp = $('knowledgeFileInput');
    if (!inp.files[0]) return showNoti('请选择文档', 'warning');
    const fd = new FormData(); fd.append('file', inp.files[0]);
    const btn = $('extractRulesBtn');
    btn.disabled = true; btn.innerHTML = '<i class="bi bi-hourglass-split"></i> 提取中…';
    const res = await fetch('/knowledge_base/upload', { method: 'POST', body: fd }).then(r => r.json()).catch(() => ({ success: false, message: '网络错误' }));
    res.success ? (showNoti(`提取成功，共 ${res.rules_extracted} 条规则`, 'success'), inp.value = '', loadKnowledgeRules()) : alert('提取失败：' + res.message);
    btn.disabled = false; btn.innerHTML = '提取规则';
}

/* ---------- AI 处理 ---------- */
async function processWithAI() {
    if (!uploadedFileUrls.length) {          // 用缓存判断
        showNoti('请先上传文件', 'warning');
        return;
    }
    const btn = $('processWithAIBtn'), log = $('processingStatus');
    btn.disabled = true;
    btn.innerHTML = '<i class="bi bi-hourglass-split"></i> 处理中…';
    log.style.display = 'block'; log.innerHTML = '正在调用 DeepSeek 模型…';
    const res = await fetch('/process_with_ai', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ file_urls: uploadedFileUrls })   // 真实 urls
    }).then(r => r.json()).catch(() => ({ success: false, message: '网络错误' }));
    if (res.success) {
        currentReport = res.result;
        displayAIResult(res.result);
        $('aiResult').style.display = 'block';
        showNoti('AI 处理完成', 'success');
    } else alert('处理失败：' + res.message);
    btn.disabled = false; btn.innerHTML = '<i class="bi bi-play-circle"></i> 开始AI处理';
}

function displayAIResult(result) {
    $('aiResultContent').innerHTML = `
      <div class="report-section"><h6>处理状态</h6><p class="text-success"><i class="bi bi-check-circle"></i> 成功</p>
      <small class="text-muted">时间：${new Date(result.processed_at).toLocaleString()}</small></div>
      <div class="report-section"><h6>检测报告</h6>
      <div class="border rounded p-3 bg-light"><pre style="white-space: pre-wrap;font-family: inherit;">${result.report}</pre></div></div>`;
}

async function saveReport() {
    if (!currentReport) return showNoti('没有可保存的报告', 'warning');
    // 实际可调用后端保存接口，这里仅推入本地缓存演示
    reportHistory.push({ ...currentReport, id: Date.now() });
    uploadedFileUrls = [];   // 清空已处理文件
    showNoti('报告已保存', 'success');
    switchSection('reports');
}

/* ---------- 报告 ---------- */
async function loadReports() {
    const box = $('reportsList');
    if (!reportHistory.length) { box.innerHTML = '<p class="text-muted">暂无报告</p>'; return; }
    box.innerHTML = '<div class="list-group">' + reportHistory.map((r, i) => `
      <div class="list-group-item">
        <div class="d-flex w-100 justify-content-between"><h6>检测报告 #${i + 1}</h6><small>${new Date(r.processed_at).toLocaleString()}</small></div>
        <p class="mb-1">文件数：${r.file_urls?.length || 0}</p>
        <div class="mt-2"><button class="btn btn-sm btn-outline-primary" onclick="viewReport(${i})">查看</button>
        <button class="btn btn-sm btn-outline-success ms-2" onclick="downloadReport(${r.id})">下载</button></div>
      </div>`).join('') + '</div>';
}

function viewReport(i) {
    const r = reportHistory[i];
    if (r?.report) {
        const modal = new bootstrap.Modal(document.createElement('div'));
        document.querySelector('.modal-content') || document.body.insertAdjacentHTML('beforeend', '<div class="modal fade" tabindex="-1"><div class="modal-dialog modal-lg"><div class="modal-content"><div class="modal-header"><h5 class="modal-title">检测报告</h5><button type="button" class="btn-close" data-bs-dismiss="modal"></button></div><div class="modal-body"><pre style="white-space: pre-wrap;font-family: inherit;"></pre></div></div></div></div>');
        document.querySelector('.modal-body pre').textContent = r.report;
        modal.show();
    }
}

async function downloadReport(id) {
    const a = document.createElement('a');
    a.href = `/download_report/${id}`;
    a.download = `cnas_report_${id}.json`;
    a.click();
}

let docRuleUrl='';   // 保存上传后的 url
$('uploadDocBtn').addEventListener('click',async()=>{
  const f=$('docRuleFile').files[0];
  if(!f)return showNoti('请选择文件','warning');
  const fd=new FormData(); fd.append('file',f);
  const btn=$('uploadDocBtn'); btn.disabled=true; btn.innerHTML='<i class="bi bi-hourglass-split"></i> 上传中…';
  const res=await fetch('/knowledge_base/upload_doc',{method:'POST',body:fd}).then(r=>r.json()).catch(()=>({success:false}));
  if(res.success){
    docRuleUrl=res.url;
    $('docUploadLog').innerText=`已上传：${f.name}，可点击“开始识别”`;
    $('extractBtn').classList.remove('d-none');
    showNoti('文档上传成功','success');
  }else alert('上传失败：'+res.message);
  btn.disabled=false; btn.innerHTML='上传文档';
});
$('extractBtn').addEventListener('click',async()=>{
  const btn=$('extractBtn'); btn.disabled=true; btn.innerHTML='<i class="bi bi-hourglass-split"></i> 识别中…';
  const res=await fetch('/knowledge_base/extract_from_url',{
    method:'POST',
    headers:{'Content-Type':'application/json'},
    body:JSON.stringify({url:docRuleUrl})
  }).then(r=>r.json()).catch(()=>({success:false}));
  res.success?(showNoti(`识别完成，共 ${res.count} 条规则已入库`,'success'),loadKnowledgeRules(),docRuleUrl='',$('extractBtn').classList.add('d-none'),$('docUploadLog').innerText=''):alert('识别失败');
  btn.disabled=false; btn.innerHTML='开始识别规则';
});
/* ---------- 暴露到全局供 HTML 调用 ---------- */
Object.assign(window, { switchSection, removeFile, clearFiles, viewReport, downloadReport });
})();   // IIFE 结束