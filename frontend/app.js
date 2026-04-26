const API_BASE = 'http://localhost:8000';
const TOKEN_KEY = 'parson_token';

let currentPuzzle = null;
let startTime = null;
let attempts = 0;
let editor = null;
let currentUserId = null;
let leaderboardSocket = null;

function getToken() {
    return localStorage.getItem(TOKEN_KEY);
}

function setToken(token) {
    localStorage.setItem(TOKEN_KEY, token);
}

function clearToken() {
    localStorage.removeItem(TOKEN_KEY);
}

function authHeaders() {
    const token = getToken();
    const headers = { 'Content-Type': 'application/json' };
    if (token) headers['Authorization'] = `Bearer ${token}`;
    return headers;
}

function showAuthScreen() {
    document.getElementById('auth-screen').classList.remove('hidden');
    document.getElementById('app-container').classList.add('hidden');
}

function showApp() {
    document.getElementById('auth-screen').classList.add('hidden');
    document.getElementById('app-container').classList.remove('hidden');
}

// Initialize app
document.addEventListener('DOMContentLoaded', async () => {
    const token = getToken();
    if (!token) {
        showAuthScreen();
        setupAuthForms();
        return;
    }
    try {
        const res = await fetch(`${API_BASE}/api/auth/me`, { headers: authHeaders() });
        if (!res.ok) {
            clearToken();
            showAuthScreen();
            setupAuthForms();
            return;
        }
        const user = await res.json();
        currentUserId = user.id;
        setHeaderUserEmail(user.email);
        
        if (user.role === 'ADMIN') {
            document.getElementById('admin-btn')?.classList.remove('hidden');
        } else {
            document.getElementById('admin-btn')?.classList.add('hidden');
        }
        
        showApp();
        await loadPuzzleSets();
        initLeaderboardWS();
    } catch (e) {
        clearToken();
        showAuthScreen();
        setupAuthForms();
    }
    setupLogout();
    setupProfileLink();
});

function showProfilePage() {
    document.getElementById('app-container').classList.add('profile-open');
    document.querySelector('.puzzle-selector').classList.add('hidden');
    document.getElementById('puzzle-area').classList.add('hidden');
    document.getElementById('leaderboard-page')?.classList.add('hidden');
    document.getElementById('profile-page').classList.remove('hidden');
    loadProfile();
}

function showPuzzleSelector() {
    document.getElementById('app-container').classList.remove('profile-open');
    document.getElementById('profile-page').classList.add('hidden');
    document.getElementById('leaderboard-page')?.classList.add('hidden');
    document.getElementById('admin-page')?.classList.add('hidden');
    document.getElementById('puzzle-area').classList.add('hidden');
    document.querySelector('.puzzle-selector').classList.remove('hidden');
}

function showAdminPage() {
    document.getElementById('app-container').classList.add('profile-open');
    document.querySelector('.puzzle-selector').classList.add('hidden');
    document.getElementById('puzzle-area').classList.add('hidden');
    document.getElementById('profile-page').classList.add('hidden');
    document.getElementById('leaderboard-page')?.classList.add('hidden');
    document.getElementById('admin-page').classList.remove('hidden');
}

async function loadProfile() {
    try {
        const res = await fetch(`${API_BASE}/api/profile`, { headers: authHeaders() });
        if (res.status === 401) {
            clearToken();
            showAuthScreen();
            setupAuthForms();
            return;
        }
        const data = await res.json();
        document.getElementById('profile-email').textContent = data.user.email;
        document.getElementById('profile-puzzles-completed').textContent = data.stats.puzzles_completed;
        const avgAttemptsEl = document.getElementById('profile-avg-attempts');
        avgAttemptsEl.textContent = data.stats.avg_attempts != null ? data.stats.avg_attempts : '—';
        const avgEl = document.getElementById('profile-avg-time');
        avgEl.textContent = data.stats.avg_time_seconds != null
            ? `${data.stats.avg_time_seconds} sec`
            : '—';
    } catch (e) {
        console.error('Failed to load profile', e);
    }
}

function setHeaderUserEmail(email) {
    const profileLink = document.getElementById('profile-link');
    if (profileLink) {
        profileLink.setAttribute('title', email || '');
    }
}

function isProfileVisible() {
    return !document.getElementById('profile-page').classList.contains('hidden');
}

function setupProfileLink() {
    document.getElementById('profile-link').addEventListener('click', (e) => {
        e.preventDefault();
        if (isProfileVisible()) {
            showPuzzleSelector();
        } else {
            showProfilePage();
        }
    });
    document.getElementById('profile-back-btn').addEventListener('click', showPuzzleSelector);

    document.getElementById('admin-btn')?.addEventListener('click', showAdminPage);
    document.getElementById('admin-back-btn')?.addEventListener('click', showPuzzleSelector);
    
    // Admin Puzzle form toggle
    document.getElementById('admin-create-puzzle-btn')?.addEventListener('click', () => {
        document.getElementById('admin-puzzle-form').classList.remove('hidden');
    });
    
    document.getElementById('admin-cancel-puzzle-btn')?.addEventListener('click', () => {
        document.getElementById('admin-puzzle-form').classList.add('hidden');
    });
    
    document.getElementById('admin-save-puzzle-btn')?.addEventListener('click', async () => {
        const payload = {
            id: document.getElementById('admin-p-id').value,
            puzzle_set_id: document.getElementById('admin-p-set').value,
            title: document.getElementById('admin-p-title').value,
            description: document.getElementById('admin-p-desc').value,
            language: "c",
            difficulty: document.getElementById('admin-p-diff').value,
            blocks_json: document.getElementById('admin-p-blocks').value,
            correct_order_json: document.getElementById('admin-p-order').value,
            has_distractors: document.getElementById('admin-p-blocks').value.includes('"is_distractor": true'),
            requires_indentation: document.getElementById('admin-p-blocks').value.includes('"indent_level":') && !document.getElementById('admin-p-blocks').value.includes('"indent_level": 0'),
            fixed_indentation: false,
            is_simplified: false
        };
        
        try {
            const res = await fetch(`${API_BASE}/api/admin/puzzle`, {
                method: 'POST',
                headers: authHeaders(),
                body: JSON.stringify(payload)
            });
            if (res.ok) {
                alert("Puzzle saved!");
                document.getElementById('admin-puzzle-form').classList.add('hidden');
                loadPuzzleSets();
            } else {
                const err = await res.json();
                alert("Error: " + err.detail);
            }
        } catch(e) {
            console.error(e);
        }
    });
}

function setupLogout() {
    const btn = document.getElementById('logout-btn');
    const handler = (e) => {
        e.preventDefault();
        clearToken();
        showAuthScreen();
        setupAuthForms();
    };
    btn.replaceWith(btn.cloneNode(true));
    document.getElementById('logout-btn').addEventListener('click', handler);
}

function setupAuthForms() {
    const tabLogin = document.getElementById('tab-login');
    const tabSignup = document.getElementById('tab-signup');
    const loginForm = document.getElementById('login-form');
    const signupForm = document.getElementById('signup-form');

    tabLogin.addEventListener('click', () => {
        tabLogin.classList.add('active');
        tabSignup.classList.remove('active');
        loginForm.classList.remove('hidden');
        signupForm.classList.add('hidden');
        document.getElementById('auth-error').classList.add('hidden');
        document.getElementById('auth-error-signup').classList.add('hidden');
    });
    tabSignup.addEventListener('click', () => {
        tabSignup.classList.add('active');
        tabLogin.classList.remove('active');
        signupForm.classList.remove('hidden');
        loginForm.classList.add('hidden');
        document.getElementById('auth-error').classList.add('hidden');
        document.getElementById('auth-error-signup').classList.add('hidden');
    });

    const signupRole = document.getElementById('signup-role');
    const signupAdminCode = document.getElementById('signup-admin-code');
    signupRole.addEventListener('change', () => {
        if (signupRole.value === 'ADMIN') {
            signupAdminCode.classList.remove('hidden');
        } else {
            signupAdminCode.classList.add('hidden');
        }
    });

    loginForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        const errEl = document.getElementById('auth-error');
        errEl.classList.add('hidden');
        const email = document.getElementById('login-email').value.trim();
        const password = document.getElementById('login-password').value;
        try {
            const res = await fetch(`${API_BASE}/api/auth/login`, {
                method: 'POST',
                headers: authHeaders(),
                body: JSON.stringify({ email, password }),
            });
            const data = await res.json().catch(() => ({}));
            if (!res.ok) {
                errEl.textContent = data.detail || 'Login failed';
                errEl.classList.remove('hidden');
                return;
            }
            setToken(data.access_token);
            currentUserId = data.user.id;
            setHeaderUserEmail(data.user.email);
            
            if (data.user.role === 'ADMIN') {
                document.getElementById('admin-btn')?.classList.remove('hidden');
            } else {
                document.getElementById('admin-btn')?.classList.add('hidden');
            }
            
            showApp();
            setupLogout();
            await loadPuzzleSets();
            initLeaderboardWS();
        } catch (err) {
            errEl.textContent = 'Network error. Try again.';
            errEl.classList.remove('hidden');
        }
    });

    signupForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        const errEl = document.getElementById('auth-error-signup');
        errEl.classList.add('hidden');
        const email = document.getElementById('signup-email').value.trim();
        const password = document.getElementById('signup-password').value;
        const role = document.getElementById('signup-role').value;
        const adminCode = document.getElementById('signup-admin-code').value;
        if (password.length < 6) {
            errEl.textContent = 'Password must be at least 6 characters';
            errEl.classList.remove('hidden');
            return;
        }
        try {
            const res = await fetch(`${API_BASE}/api/auth/signup`, {
                method: 'POST',
                headers: authHeaders(),
                body: JSON.stringify({ email, password, role: role, admin_code: adminCode }),
            });
            const data = await res.json().catch(() => ({}));
            if (!res.ok) {
                errEl.textContent = data.detail || 'Sign up failed';
                errEl.classList.remove('hidden');
                return;
            }
            setToken(data.access_token);
            currentUserId = data.user.id;
            setHeaderUserEmail(data.user.email);
            
            if (data.user.role === 'ADMIN') {
                document.getElementById('admin-btn')?.classList.remove('hidden');
            } else {
                document.getElementById('admin-btn')?.classList.add('hidden');
            }
            
            showApp();
            setupLogout();
            await loadPuzzleSets();
            initLeaderboardWS();
        } catch (err) {
            errEl.textContent = 'Network error. Try again.';
            errEl.classList.remove('hidden');
        }
    });
}

async function loadPuzzleSets() {
    try {
        const response = await fetch(`${API_BASE}/api/puzzle-sets`, { headers: authHeaders() });
        const data = await response.json();
        const setsList = document.getElementById('puzzle-sets-list');
        setsList.innerHTML = '';
        data.puzzle_sets.forEach(set => {
            const card = document.createElement('div');
            card.className = 'puzzle-set-card';
            card.innerHTML = `
                <h3>${set.title}</h3>
                <p>${set.description}</p>
            `;
            card.addEventListener('click', () => loadPuzzle(set.id));
            setsList.appendChild(card);
        });
    } catch (error) {
        console.error('Failed to load puzzle sets:', error);
    }
}

async function loadPuzzle(puzzleSetId) {
    try {
        const response = await fetch(`${API_BASE}/api/puzzle/${puzzleSetId}`, { headers: authHeaders() });
        if (response.status === 401) {
            clearToken();
            showAuthScreen();
            setupAuthForms();
            return;
        }
        const puzzle = await response.json();
        currentPuzzle = puzzle;
        startTime = Date.now();
        attempts = 0;

        document.querySelector('.puzzle-selector').classList.add('hidden');
        document.getElementById('puzzle-area').classList.remove('hidden');

        document.getElementById('puzzle-title').textContent = puzzle.title;
        document.getElementById('puzzle-description').textContent = puzzle.description || '';

        const difficultyBadge = document.getElementById('difficulty-badge');
        difficultyBadge.textContent = puzzle.difficulty;
        difficultyBadge.className = `difficulty-badge ${puzzle.difficulty}`;

        renderBlocks(puzzle.blocks);
        document.getElementById('feedback-area').classList.add('hidden');
        setTimeout(syncBlocksToEditor, 100);
    } catch (error) {
        console.error('Failed to load puzzle:', error);
        alert('Failed to load puzzle. Please try again.');
    }
}

function renderBlocks(blocks) {
    const blocksList = document.getElementById('blocks-list');
    blocksList.innerHTML = '';
    blocks.forEach((block) => {
        blocksList.appendChild(createBlockElement(block));
    });
    makeSortable(blocksList);
}

function createBlockElement(block) {
    const div = document.createElement('div');
    div.className = `block-item ${block.is_locked ? 'locked' : ''}`;
    div.dataset.blockId = block.id;
    div.dataset.indentLevel = block.indent_level || 0;
    if (!block.is_locked) div.draggable = true;

    const indent = block.indent_level || 0;
    const indentSpaces = '    '.repeat(indent);

    div.innerHTML = `
        <div class="block-indent" onclick="toggleIndent(event, '${block.id}')"></div>
        <div class="block-content">${indentSpaces}${escapeHtml(block.content)}</div>
        <div class="block-actions">
            ${!block.is_locked ? `<button class="btn-indent" onclick="increaseIndent('${block.id}')">→</button>
            <button class="btn-indent" onclick="decreaseIndent('${block.id}')">←</button>` : ''}
        </div>
    `;
    return div;
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

function makeSortable(container) {
    container.addEventListener('dragstart', (e) => {
        if (e.target.classList.contains('block-item') && !e.target.classList.contains('locked')) {
            e.target.classList.add('dragging');
            e.dataTransfer.effectAllowed = 'move';
            e.dataTransfer.setData('text/html', e.target.outerHTML);
        }
    });
    container.addEventListener('dragend', (e) => {
        if (e.target.classList.contains('block-item')) e.target.classList.remove('dragging');
        syncBlocksToEditor();
    });
    container.addEventListener('dragover', (e) => {
        e.preventDefault();
        e.dataTransfer.dropEffect = 'move';
        const afterElement = getDragAfterElement(container, e.clientY);
        const dragging = document.querySelector('.dragging');
        if (afterElement == null) container.appendChild(dragging);
        else container.insertBefore(dragging, afterElement);
    });
    container.addEventListener('drop', (e) => e.preventDefault());
}

function getDragAfterElement(container, y) {
    const draggableElements = [...container.querySelectorAll('.block-item:not(.dragging)')];
    return draggableElements.reduce(
        (closest, child) => {
            const box = child.getBoundingClientRect();
            const offset = y - box.top - box.height / 2;
            if (offset < 0 && offset > closest.offset) return { offset: offset, element: child };
            return closest;
        },
        { offset: Number.NEGATIVE_INFINITY }
    ).element;
}

function increaseIndent(blockId) {
    const blockElement = document.querySelector(`[data-block-id="${blockId}"]`);
    if (!blockElement || blockElement.classList.contains('locked')) return;
    let currentIndent = parseInt(blockElement.dataset.indentLevel) || 0;
    currentIndent = Math.min(currentIndent + 1, 5);
    blockElement.dataset.indentLevel = currentIndent;
    updateBlockIndent(blockElement, currentIndent);
    syncBlocksToEditor();
}

function decreaseIndent(blockId) {
    const blockElement = document.querySelector(`[data-block-id="${blockId}"]`);
    if (!blockElement || blockElement.classList.contains('locked')) return;
    let currentIndent = parseInt(blockElement.dataset.indentLevel) || 0;
    currentIndent = Math.max(currentIndent - 1, 0);
    blockElement.dataset.indentLevel = currentIndent;
    updateBlockIndent(blockElement, currentIndent);
    syncBlocksToEditor();
}

function updateBlockIndent(blockElement, indentLevel) {
    const contentDiv = blockElement.querySelector('.block-content');
    const indentSpaces = '    '.repeat(indentLevel);
    const originalContent = contentDiv.textContent.trim();
    contentDiv.textContent = indentSpaces + originalContent;
}

async function checkAnswer() {
    if (!currentPuzzle || !getToken()) return;

    const blocksList = document.getElementById('blocks-list');
    const blockElements = blocksList.querySelectorAll('.block-item');
    const submittedBlocks = Array.from(blockElements).map((el) => ({
        id: el.dataset.blockId,
        content: el.querySelector('.block-content').textContent.trim(),
        indent_level: parseInt(el.dataset.indentLevel) || 0,
        is_distractor: false,
    }));
    const timeElapsed = (Date.now() - startTime) / 1000;

    try {
        const response = await fetch(`${API_BASE}/api/puzzle/check`, {
            method: 'POST',
            headers: authHeaders(),
            body: JSON.stringify({
                puzzle_id: currentPuzzle.id,
                blocks: submittedBlocks,
                time_elapsed: timeElapsed,
            }),
        });
        if (response.status === 401) {
            clearToken();
            showAuthScreen();
            setupAuthForms();
            return;
        }
        const result = await response.json();
        attempts = result.attempts;
        document.getElementById('attempts-counter').textContent = `Attempts: ${attempts}`;
        showFeedback(result, blockElements, timeElapsed);
        if (result.correct) {
            setTimeout(() => {
                alert(`Congratulations! You solved it in ${Math.round(timeElapsed)} seconds with ${attempts} attempt(s)!`);
            }, 500);
        }
    } catch (error) {
        console.error('Failed to check answer:', error);
        alert('Failed to check answer. Please try again.');
    }
}

function showFeedback(result, blockElements, timeElapsed) {
    const feedbackArea = document.getElementById('feedback-area');
    feedbackArea.classList.remove('hidden');
    feedbackArea.className = `feedback-area ${result.correct ? 'success' : 'error'}`;
    blockElements.forEach((el) => {
        el.classList.remove('correct-position', 'incorrect-position', 'correct-indent', 'incorrect-indent');
    });
    if (result.correct) {
        feedbackArea.innerHTML = `
            <h3>✅ Correct! Well done!</h3>
            <p>You completed this puzzle in ${Math.round(timeElapsed || 0)} seconds.</p>
        `;
        blockElements.forEach((el) => {
            el.classList.add('correct-position', 'correct-indent');
        });
    } else {
        feedbackArea.innerHTML = `
            <h3>❌ Not quite right. Try again!</h3>
            <p>Attempts: ${result.attempts} | Failures: ${result.failures}</p>
            <div class="feedback-details">
                ${result.feedback.map((fb) => `
                    <div class="feedback-item ${fb.position_correct && fb.indent_correct ? 'correct' : 'incorrect'}">
                        <span class="feedback-icon">${fb.position_correct && fb.indent_correct ? '✓' : '✗'}</span>
                        <span>Block ${fb.block_id}: Position ${fb.position_correct ? '✓' : '✗'}, Indent ${fb.indent_correct ? '✓' : '✗'}</span>
                    </div>
                `).join('')}
            </div>
        `;
        result.feedback.forEach((fb) => {
            const blockEl = Array.from(blockElements).find((el) => el.dataset.blockId === fb.block_id);
            if (blockEl) {
                blockEl.classList.add(fb.position_correct ? 'correct-position' : 'incorrect-position');
                blockEl.classList.add(fb.indent_correct ? 'correct-indent' : 'incorrect-indent');
            }
        });
    }
}

function resetPuzzle() {
    if (currentPuzzle) {
        renderBlocks(currentPuzzle.blocks);
        document.getElementById('feedback-area').classList.add('hidden');
        startTime = Date.now();
    }
}

function newPuzzle() {
    document.querySelector('.puzzle-selector').classList.remove('hidden');
    document.getElementById('puzzle-area').classList.add('hidden');
    currentPuzzle = null;
}

document.getElementById('check-answer-btn').addEventListener('click', checkAnswer);
document.getElementById('reset-btn').addEventListener('click', resetPuzzle);
document.getElementById('new-puzzle-btn').addEventListener('click', newPuzzle);

window.increaseIndent = increaseIndent;
window.decreaseIndent = decreaseIndent;
window.toggleIndent = function (event, blockId) {
    const blockElement = document.querySelector(`[data-block-id="${blockId}"]`);
    if (!blockElement || blockElement.classList.contains('locked')) return;
    let currentIndent = parseInt(blockElement.dataset.indentLevel) || 0;
    currentIndent = (currentIndent + 1) % 6;
    blockElement.dataset.indentLevel = currentIndent;
    updateBlockIndent(blockElement, currentIndent);
    syncBlocksToEditor();
    event.stopPropagation();
};

// --- Editor & Execution Logic ---
require(['vs/editor/editor.main'], function () {
    editor = monaco.editor.create(document.getElementById('editor-container'), {
        value: '// Arrange blocks to generate code...\n',
        language: 'c',
        theme: 'vs-dark',
        automaticLayout: true,
        minimap: { enabled: false },
        fontSize: 14,
        fontFamily: "'Consolas', 'Courier New', monospace"
    });
});

function syncBlocksToEditor() {
    if (!editor) return;
    const blocksList = document.getElementById('blocks-list');
    if (!blocksList) return;
    const blockElements = blocksList.querySelectorAll('.block-item');
    let code = '';
    blockElements.forEach((el) => {
        code += el.querySelector('.block-content').textContent + '\\n';
    });
    // Add required main wrapper if it doesn't exist to make it runnable C code
    if (code.trim() !== '' && !code.includes('int main')) {
        code = '#include <stdio.h>\\n\\nint main() {\\n' + code + '    return 0;\\n}\\n';
    }
    editor.setValue(code);
}

document.getElementById('run-code-btn').addEventListener('click', async () => {
    if (!editor) return;
    const code = editor.getValue();
    const terminal = document.getElementById('terminal-output');
    terminal.innerHTML = '<span class="terminal-info">Running code on Judge0 CE... Please wait.</span>';

    try {
        const res = await fetch(`${API_BASE}/api/execute`, {
            method: 'POST',
            headers: authHeaders(),
            body: JSON.stringify({ code: code, language_id: 50 }) // 50 = C (GCC 9.2.0)
        });

        const result = await res.json().catch(() => ({}));

        if (!res.ok) {
            terminal.innerHTML = `<span class="terminal-error">Execution Error: ${result.detail || res.statusText}</span>`;
            return;
        }

        let outputHTML = '';
        if (result.compile_output) {
            outputHTML += `<span class="terminal-error">Compile Output:\\n${escapeHtml(result.compile_output)}</span>\\n\\n`;
        }
        if (result.stdout) {
            outputHTML += `<span>${escapeHtml(result.stdout)}</span>\\n`;
        }
        if (result.stderr) {
            outputHTML += `<span class="terminal-error">${escapeHtml(result.stderr)}</span>\\n`;
        }

        if (!result.stdout && !result.stderr && !result.compile_output) {
            outputHTML += `<span class="terminal-info">Program finished with no output.</span>\\n`;
        }

        outputHTML += `\\n<span class="terminal-info">Status: ${result.status || 'Unknown'} | Time: ${result.time || 0}s | Memory: ${result.memory || 0}KB</span>`;
        terminal.innerHTML = outputHTML;

    } catch (err) {
        terminal.innerHTML = `<span class="terminal-error">Network Error: ${err.message}</span>`;
    }
});

// --- Leaderboard Logic ---
function showLeaderboardPage() {
    document.getElementById('app-container').classList.add('profile-open');
    document.querySelector('.puzzle-selector').classList.add('hidden');
    document.getElementById('puzzle-area').classList.add('hidden');
    document.getElementById('profile-page').classList.add('hidden');
    document.getElementById('leaderboard-page').classList.remove('hidden');
    fetchLeaderboard();
}

document.getElementById('leaderboard-btn').addEventListener('click', showLeaderboardPage);
document.getElementById('leaderboard-back-btn').addEventListener('click', showPuzzleSelector);

function initLeaderboardWS() {
    if (leaderboardSocket) return;
    const wsUrl = API_BASE.replace(/^http/, 'ws') + '/api/leaderboard/ws';
    leaderboardSocket = new WebSocket(wsUrl);

    leaderboardSocket.onmessage = (event) => {
        try {
            const data = JSON.parse(event.data);
            const lbPage = document.getElementById('leaderboard-page');
            if (data.leaderboard && lbPage && !lbPage.classList.contains('hidden')) {
                renderLeaderboard(data.leaderboard);
            }
        } catch (e) { }
    };

    leaderboardSocket.onclose = () => {
        leaderboardSocket = null;
        // Try reconnecting quietly in the background
        setTimeout(initLeaderboardWS, 5000);
    };
}

async function fetchLeaderboard() {
    try {
        const res = await fetch(`${API_BASE}/api/leaderboard`, { headers: authHeaders() });
        const data = await res.json();
        if (data.leaderboard) {
            renderLeaderboard(data.leaderboard);
        }
    } catch (err) {
        console.error("Failed to fetch leaderboard", err);
    }
}

function renderLeaderboard(leaderboard) {
    const tbody = document.getElementById('leaderboard-body');
    if (!tbody) return;

    tbody.innerHTML = '';
    leaderboard.forEach(user => {
        const tr = document.createElement('tr');
        if (user.user_id === currentUserId) {
            tr.classList.add('current-user');
        }
        tr.classList.add(`rank-${user.rank}`);

        const rankHtml = user.rank <= 3
            ? `<span class="rank-badge">${user.rank}</span>`
            : user.rank;

        tr.innerHTML = `
            <td>${rankHtml}</td>
            <td>${escapeHtml(user.username)}</td>
            <td><strong>${user.score}</strong></td>
            <td>${user.solved}</td>
            <td>${user.avg_time !== null ? user.avg_time + 's' : '-'}</td>
            <td>${user.failures}</td>
        `;
        tbody.appendChild(tr);
    });
}
