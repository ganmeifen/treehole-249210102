/*
 * 树洞 V2.0 前端逻辑
 * 与 Flask 后端通过 fetch 交互，接口统一挂在前缀（学号）下面。
 */

/* ---------- 1. 接口前缀：兼容 /249210102 与 /249210102/ ---------- */
const PREFIX = window.location.pathname
    .replace(/index\.html$/, '')
    .replace(/\/+$/, '');           // '/249210102' 或 ''
// 云平台分享链接带 sharecode 时，自动透传给接口，避免禁用 Cookie 时 403
const SHARE_CODE = new URLSearchParams(window.location.search).get('sharecode');
const api = (path) => `${PREFIX}${path}${SHARE_CODE ? `?sharecode=${encodeURIComponent(SHARE_CODE)}` : ''}`;
const HEADERS = {};

/* ---------- 2. DOM ---------- */
const authorInput = document.getElementById('authorInput');
const msgInput = document.getElementById('msgInput');
const sendBtn = document.getElementById('sendBtn');
const msgList = document.getElementById('msgList');
const charCount = document.getElementById('charCount');
const authorError = document.getElementById('authorError');
const contentError = document.getElementById('contentError');
const provinceBoard = document.getElementById('provinceBoard');
const emptyState = document.getElementById('emptyState');
const statTotal = document.getElementById('statTotal');
const statLikes = document.getElementById('statLikes');

let messages = [];

/* ---------- 3. 工具 ---------- */
function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;   // 用 textContent 防 XSS
    return node;
}

function showError(field, message) {
    const input = field === 'author' ? authorInput : msgInput;
    const tip = field === 'author' ? authorError : contentError;
    tip.textContent = message;
    input.classList.add('invalid');
    input.classList.remove('shake');
    void input.offsetWidth;              // 重置动画
    input.classList.add('shake');
    input.focus();
}

function clearErrors() {
    authorError.textContent = '';
    contentError.textContent = '';
    authorInput.classList.remove('invalid');
    msgInput.classList.remove('invalid');
}

/* ---------- 4. 渲染 ---------- */
function buildCard(msg) {
    const li = el('li', 'message-card');
    li.dataset.id = msg.id;

    // 头部：头像 + 昵称 + 时间
    const head = el('div', 'card-head');
    const avatar = el('div', 'avatar', (msg.author || '匿').slice(0, 1));
    const who = el('div', 'who');
    who.append(el('span', 'nick', msg.author));
    who.append(el('span', 'time', msg.time));
    head.append(avatar, who);

    // 正文
    const body = el('p', 'msg-content', msg.content);

    // 底部：点赞 + 省份 + 删除
    const foot = el('div', 'card-foot');

    const likeBtn = el('button', 'btn-like');
    likeBtn.type = 'button';
    likeBtn.title = '给这条留言点个赞';
    const thumb = el('span', 'thumb', '👍');
    const count = el('span', 'like-count', String(msg.likes));
    likeBtn.append(thumb, count);
    likeBtn.addEventListener('click', () => likeMessage(msg.id, likeBtn));

    const tag = el('span', 'tag-province', `🌏 来自 ${msg.province}`);
    if (msg.ip) tag.title = `IP：${msg.ip}`;

    const delBtn = el('button', 'btn-delete', '删除');
    delBtn.type = 'button';
    delBtn.addEventListener('click', () => removeMessage(msg.id));

    foot.append(likeBtn, tag, delBtn);
    li.append(head, body, foot);
    return li;
}

function renderMessages() {
    msgList.replaceChildren(...messages.map(buildCard));
    emptyState.hidden = messages.length > 0;
    updateStats();
}

function updateStats() {
    statTotal.textContent = messages.length;
    statLikes.textContent = messages.reduce((sum, m) => sum + (m.likes || 0), 0);

    // 省份分布
    const counter = new Map();
    messages.forEach((m) => {
        const p = m.province || '未知';
        counter.set(p, (counter.get(p) || 0) + 1);
    });
    const chips = [...counter.entries()]
        .sort((a, b) => b[1] - a[1])
        .map(([name, num]) => {
            const chip = el('span', 'province-chip', `${name} · ${num}`);
            return chip;
        });
    provinceBoard.replaceChildren(...chips);
    provinceBoard.hidden = messages.length === 0;
}

/* ---------- 5. 加载列表 ---------- */
async function loadMessages() {
    try {
        const res = await fetch(api('/api/messages'), { headers: HEADERS });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        messages = await res.json();
        renderMessages();
    } catch (err) {
        console.error('加载留言失败', err);
        const tip = el('li', 'message-card load-error', `加载留言失败：${err.message}`);
        msgList.replaceChildren(tip);
    }
}

/* ---------- 6. 点赞（AJAX，不刷新页面） ---------- */
async function likeMessage(id, btn) {
    if (btn.disabled) return;
    btn.disabled = true;
    try {
        const res = await fetch(api(`/api/messages/${id}/like`), {
            method: 'POST',
            headers: HEADERS,
        });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const data = await res.json();

        btn.querySelector('.like-count').textContent = data.likes;
        btn.classList.add('liked', 'pop');
        setTimeout(() => btn.classList.remove('pop'), 320);

        const target = messages.find((m) => m.id === id);
        if (target) target.likes = data.likes;
        updateStats();
    } catch (err) {
        console.error('点赞失败', err);
        alert('点赞失败，请稍后再试');
    } finally {
        btn.disabled = false;
    }
}

/* ---------- 7. 删除 ---------- */
async function removeMessage(id) {
    if (!confirm('确定要删除这条树洞吗？')) return;
    try {
        const res = await fetch(api(`/api/messages/${id}`), {
            method: 'DELETE',
            headers: HEADERS,
        });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        await loadMessages();
    } catch (err) {
        console.error('删除失败', err);
        alert('删除失败，请稍后重试');
    }
}

/* ---------- 8. 发布留言（含输入校验） ---------- */
async function submitMessage() {
    clearErrors();
    const author = authorInput.value.trim();
    const content = msgInput.value.trim();

    let valid = true;
    if (!author) {
        showError('author', '请先填写昵称');
        valid = false;
    }
    if (!content) {
        showError('content', '留言内容不能为空');
        valid = false;
    }
    if (!valid) return;              // 直接 return，请求不会发出去

    sendBtn.disabled = true;
    sendBtn.textContent = '发送中…';
    try {
        const res = await fetch(api('/api/messages'), {
            method: 'POST',
            headers: { ...HEADERS, 'Content-Type': 'application/json' },
            body: JSON.stringify({ author, content }),
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);

        msgInput.value = '';
        charCount.textContent = '0/200';
        await loadMessages();
    } catch (err) {
        console.error('发送失败', err);
        alert(`发送失败：${err.message}`);
    } finally {
        sendBtn.disabled = false;
        sendBtn.textContent = '投进树洞 🕳️';
    }
}

/* ---------- 9. 事件绑定 ---------- */
sendBtn.addEventListener('click', submitMessage);

msgInput.addEventListener('input', () => {
    const len = msgInput.value.length;
    charCount.textContent = `${len}/200`;
    charCount.classList.toggle('limit', len >= 200);
});

authorInput.addEventListener('input', () => {
    if (authorInput.value.trim()) {
        authorInput.classList.remove('invalid');
        authorError.textContent = '';
    }
});

msgInput.addEventListener('input', () => {
    if (msgInput.value.trim()) {
        msgInput.classList.remove('invalid');
        contentError.textContent = '';
    }
});

/* ---------- 10. 初始化 ---------- */
loadMessages();
