// ===== Spaceman Speech - Frontend Logic =====

const API_URL = '/api/optimize';
const TEST_PROMPT_URL = '/api/test-prompt';

// Strategy display names
const STRATEGY_NAMES = {
    'mild': 'Space Cadet',
    'spaceman': 'Spaceman',
    'extreme': 'Space Marine',
    'command': 'Space Commander',
};

// DOM refs
const inputPrompt = document.getElementById('inputPrompt');
const optimizeBtn = document.getElementById('optimizeBtn');
const strategySelect = document.getElementById('strategySelect');
const thresholdRange = document.getElementById('thresholdRange');
const thresholdValue = document.getElementById('thresholdValue');
const resultsFieldset = document.getElementById('resultsFieldset');
const tabList = document.getElementById('tabList');
const copyBtn = document.getElementById('copyBtn');
const statusText = document.getElementById('statusText');
const statusTokens = document.getElementById('statusTokens');
const historyList = document.getElementById('historyList');
const aigModelSelect = document.getElementById('aigModelSelect');
const testPromptBtn = document.getElementById('testPromptBtn');
const testPromptOutput = document.getElementById('testPromptOutput');

// State
let currentResult = null;
let activeTab = 'best';
let history = JSON.parse(localStorage.getItem('spaceman_history') || '[]');

// ===== Threshold slider =====
thresholdRange.addEventListener('input', () => {
    thresholdValue.textContent = parseFloat(thresholdRange.value).toFixed(2);
});

// ===== Tab switching =====
tabList.addEventListener('click', (e) => {
    const btn = e.target.closest('button[role="tab"]');
    if (!btn) return;

    // Update aria-selected
    tabList.querySelectorAll('button').forEach(b => b.setAttribute('aria-selected', 'false'));
    btn.setAttribute('aria-selected', 'true');

    // Show/hide panels
    activeTab = btn.dataset.tab;
    document.querySelectorAll('.tab-panel').forEach(p => {
        p.hidden = p.id !== `tab-${activeTab}`;
        if (!p.hidden) p.classList.add('active');
        else p.classList.remove('active');
    });
});

// ===== Optimize =====
optimizeBtn.addEventListener('click', async () => {
    const text = inputPrompt.value.trim();
    if (!text) {
        statusText.textContent = 'Error: Please enter a prompt.';
        return;
    }

    const strategy = strategySelect.value === 'auto' ? null : strategySelect.value;
    const threshold = parseFloat(thresholdRange.value);

    optimizeBtn.classList.add('loading');
    optimizeBtn.disabled = true;
    statusText.textContent = 'Optimizing...';

    try {
        const resp = await fetch(API_URL, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                text: text,
                strategy: strategy,
                similarity_threshold: threshold,
            }),
        });

        if (!resp.ok) {
            const err = await resp.json().catch(() => ({ detail: resp.statusText }));
            throw new Error(err.detail || 'Server error');
        }

        currentResult = await resp.json();
        renderResults(currentResult);
        addToHistory(currentResult);
        statusText.textContent = 'Done.';
        statusTokens.textContent = `Tokens: ${currentResult.original_token_count} → ${currentResult.best.token_count}`;
    } catch (err) {
        statusText.textContent = `Error: ${err.message}`;
    } finally {
        optimizeBtn.classList.remove('loading');
        optimizeBtn.disabled = false;
    }
});

// ===== Cloudflare AI Gateway: test prompt =====
testPromptBtn.addEventListener('click', async () => {
    const text = inputPrompt.value.trim();
    if (!text) {
        statusText.textContent = 'Error: Enter a prompt in Original Prompt first.';
        return;
    }

    const model = aigModelSelect.value;
    testPromptBtn.classList.add('loading');
    testPromptBtn.disabled = true;
    testPromptOutput.value = '';
    statusText.textContent = 'Contacting AI Gateway...';

    try {
        const resp = await fetch(TEST_PROMPT_URL, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ text, model }),
        });

        if (!resp.ok) {
            const err = await resp.json().catch(() => ({ detail: resp.statusText }));
            const d = err.detail;
            const msg = Array.isArray(d) ? d.map((e) => e.msg || e).join(' ') : (d || resp.statusText);
            throw new Error(msg);
        }

        const data = await resp.json();
        testPromptOutput.value = data.content;
        statusText.textContent = `AI Gateway: ${data.model} — done.`;
    } catch (err) {
        testPromptOutput.value = '';
        statusText.textContent = `Error: ${err.message}`;
    } finally {
        testPromptBtn.classList.remove('loading');
        testPromptBtn.disabled = false;
    }
});

// ===== Render results =====
function renderResults(result) {
    resultsFieldset.style.display = '';

    // Populate best tab
    document.getElementById('result-best').value = result.best.text;
    document.getElementById('metrics-best').innerHTML = formatMetrics(result.best, result.original_token_count);

    // Populate strategy tabs
    for (const v of result.variants) {
        const textarea = document.getElementById(`result-${v.strategy}`);
        const metrics = document.getElementById(`metrics-${v.strategy}`);
        if (textarea) textarea.value = v.text;
        if (metrics) metrics.innerHTML = formatMetrics(v, result.original_token_count);
    }

    // Auto-select best tab
    const bestTabBtn = tabList.querySelector('[data-tab="best"]');
    if (bestTabBtn) bestTabBtn.click();
}

function formatMetrics(variant, originalTokens) {
    const savings = ((1 - variant.token_count / originalTokens) * 100).toFixed(1);
    const savingsNum = parseFloat(savings);
    let savingsClass = 'savings-low';
    if (savingsNum >= 30) savingsClass = 'savings-good';
    else if (savingsNum >= 15) savingsClass = 'savings-ok';

    const displayName = STRATEGY_NAMES[variant.strategy] || variant.strategy;
    return `Tokens: ${originalTokens} &rarr; ${variant.token_count} ` +
        `(<span class="${savingsClass}">${savings}% saved</span>) ` +
        `&nbsp;|&nbsp; Similarity: ${variant.similarity.toFixed(2)} ` +
        `&nbsp;|&nbsp; Strategy: ${displayName}`;
}

// ===== Copy to clipboard =====
copyBtn.addEventListener('click', () => {
    const activePanel = document.querySelector('.tab-panel.active textarea');
    if (activePanel && activePanel.value) {
        navigator.clipboard.writeText(activePanel.value).then(() => {
            statusText.textContent = 'Copied to clipboard!';
            setTimeout(() => { statusText.textContent = 'Ready.'; }, 2000);
        });
    }
});

// ===== History =====
function addToHistory(result) {
    const entry = {
        timestamp: new Date().toLocaleTimeString(),
        original: result.original_text.substring(0, 60) + (result.original_text.length > 60 ? '...' : ''),
        savings: result.savings_percent,
        best_strategy: result.best.strategy,
        full: result,
    };
    history.unshift(entry);
    if (history.length > 20) history.pop();
    localStorage.setItem('spaceman_history', JSON.stringify(history));
    renderHistory();
}

function renderHistory() {
    historyList.innerHTML = '';
    for (let i = 0; i < history.length; i++) {
        const h = history[i];
        const opt = document.createElement('option');
        opt.value = i;
        const displayName = STRATEGY_NAMES[h.best_strategy] || h.best_strategy;
        opt.textContent = `[${h.timestamp}] ${displayName} -${h.savings}% | ${h.original}`;
        historyList.appendChild(opt);
    }
}

historyList.addEventListener('dblclick', () => {
    const idx = parseInt(historyList.value);
    if (!isNaN(idx) && history[idx]) {
        currentResult = history[idx].full;
        inputPrompt.value = currentResult.original_text;
        renderResults(currentResult);
        statusText.textContent = 'Loaded from history.';
    }
});

// ===== Help popup =====
const helpMenuBtn = document.getElementById('helpMenuBtn');
const helpWindow = document.getElementById('helpWindow');
const helpCloseBtn = document.getElementById('helpCloseBtn');

helpMenuBtn.addEventListener('click', () => {
    if (helpWindow.style.display === 'none') {
        helpWindow.style.display = '';
        helpWindow.style.left = Math.max(0, (window.innerWidth - 420) / 2) + 'px';
        helpWindow.style.top = Math.max(0, (window.innerHeight - 400) / 2) + 'px';
    } else {
        helpWindow.style.display = 'none';
    }
});

helpCloseBtn.addEventListener('click', () => {
    helpWindow.style.display = 'none';
});

// ===== Draggable windows =====
function makeDraggable(windowEl) {
    const titleBar = windowEl.querySelector('.title-bar');
    if (!titleBar) return;

    let isDragging = false;
    let offsetX = 0;
    let offsetY = 0;

    titleBar.addEventListener('mousedown', (e) => {
        // Don't drag if clicking buttons inside title bar
        if (e.target.closest('button')) return;
        isDragging = true;
        offsetX = e.clientX - windowEl.offsetLeft;
        offsetY = e.clientY - windowEl.offsetTop;
    });

    document.addEventListener('mousemove', (e) => {
        if (!isDragging) return;
        e.preventDefault();
        windowEl.style.left = (e.clientX - offsetX) + 'px';
        windowEl.style.top = (e.clientY - offsetY) + 'px';
    });

    document.addEventListener('mouseup', () => {
        isDragging = false;
    });
}

// Center main window on load, then make draggable
const mainWindow = document.getElementById('mainWindow');
mainWindow.style.left = Math.max(0, (window.innerWidth - mainWindow.offsetWidth) / 2) + 'px';
mainWindow.style.top = Math.max(0, (window.innerHeight - mainWindow.offsetHeight) / 2) + 'px';
makeDraggable(mainWindow);
makeDraggable(helpWindow);

// ===== Minimize / Maximize / Close =====
let savedPos = null;
let isMaximized = false;

// Minimize - collapse to taskbar button at bottom
document.getElementById('mainMinBtn').addEventListener('click', () => {
    mainWindow.style.display = 'none';
    document.getElementById('taskbar').style.display = '';
});

// Taskbar button restores
document.getElementById('taskbarBtn').addEventListener('click', () => {
    mainWindow.style.display = '';
    document.getElementById('taskbar').style.display = 'none';
});

// Maximize - toggle fullscreen
document.getElementById('mainMaxBtn').addEventListener('click', () => {
    if (!isMaximized) {
        savedPos = {
            left: mainWindow.style.left,
            top: mainWindow.style.top,
            width: mainWindow.style.width,
            maxWidth: mainWindow.style.maxWidth,
            maxHeight: mainWindow.style.maxHeight,
        };
        mainWindow.style.left = '0px';
        mainWindow.style.top = '0px';
        mainWindow.style.width = '100vw';
        mainWindow.style.maxWidth = '100vw';
        mainWindow.style.maxHeight = '100vh';
        isMaximized = true;
    } else {
        mainWindow.style.left = savedPos.left;
        mainWindow.style.top = savedPos.top;
        mainWindow.style.width = savedPos.width || '';
        mainWindow.style.maxWidth = savedPos.maxWidth || '';
        mainWindow.style.maxHeight = savedPos.maxHeight || '';
        isMaximized = false;
    }
});

// Close - show a classic "Are you sure?" dialog
document.getElementById('mainCloseBtn').addEventListener('click', () => {
    const closeDialog = document.getElementById('closeDialog');
    closeDialog.style.display = '';
    closeDialog.style.left = Math.max(0, (window.innerWidth - 360) / 2) + 'px';
    closeDialog.style.top = Math.max(0, (window.innerHeight - 180) / 2) + 'px';
});

document.getElementById('closeYesBtn').addEventListener('click', () => {
    mainWindow.style.display = 'none';
    document.getElementById('closeDialog').style.display = 'none';
    // Show BSOD easter egg
    document.getElementById('bsod').style.display = 'flex';
});

document.getElementById('closeNoBtn').addEventListener('click', () => {
    document.getElementById('closeDialog').style.display = 'none';
});

// BSOD click to restore
document.getElementById('bsod').addEventListener('click', () => {
    document.getElementById('bsod').style.display = 'none';
    mainWindow.style.display = '';
});

// ===== Easter Egg: Space Windows Update =====
const galaxyHotspot = document.getElementById('galaxyHotspot');
const updateWindow = document.getElementById('updateWindow');
const updateCloseBtn = document.getElementById('updateCloseBtn');
const updateInstallBtn = document.getElementById('updateInstallBtn');
const updateLaterBtn = document.getElementById('updateLaterBtn');
const updateProgressArea = document.getElementById('updateProgressArea');
const updateProgressBar = document.getElementById('updateProgressBar');
const updatePercent = document.getElementById('updatePercent');
const updateStatusText = document.getElementById('updateStatusText');
const updateButtons = document.getElementById('updateButtons');
const updateDoneMsg = document.getElementById('updateDoneMsg');

galaxyHotspot.addEventListener('click', () => {
    // Reset state
    updateProgressArea.style.display = 'none';
    updateButtons.style.display = '';
    updateDoneMsg.style.display = 'none';
    updateProgressBar.style.width = '0%';
    updatePercent.textContent = '0%';
    updateInstallBtn.disabled = false;

    updateWindow.style.display = '';
    updateWindow.style.left = Math.max(0, (window.innerWidth - 480) / 2) + 'px';
    updateWindow.style.top = Math.max(0, (window.innerHeight - 450) / 2) + 'px';
});

updateCloseBtn.addEventListener('click', () => {
    updateWindow.style.display = 'none';
});

updateLaterBtn.addEventListener('click', () => {
    updateWindow.style.display = 'none';
});

updateInstallBtn.addEventListener('click', () => {
    updateInstallBtn.disabled = true;
    updateProgressArea.style.display = '';

    const messages = [
        'Downloading Warp Drive Tokenizer...',
        'Installing Spaceman Speech Engine v2.0...',
        'Calibrating alien language neural nets...',
        'Compiling Klingon grammar rules...',
        'Translating Groot vocabulary (I am Groot)...',
        'Optimizing warp core token buffer...',
        'Deploying asteroid firewall...',
        'Finalizing hyperspace compression...',
    ];

    let progress = 0;
    let msgIndex = 0;

    const interval = setInterval(() => {
        progress += Math.random() * 15 + 3;
        if (progress > 100) progress = 100;

        updateProgressBar.style.width = Math.floor(progress) + '%';
        updatePercent.textContent = Math.floor(progress) + '%';

        if (Math.floor(progress) % 12 < 8 && msgIndex < messages.length) {
            updateStatusText.textContent = messages[msgIndex];
            msgIndex++;
        }

        if (progress >= 100) {
            clearInterval(interval);
            updateStatusText.textContent = 'Installation complete!';
            updateButtons.style.display = 'none';
            updateDoneMsg.style.display = '';
        }
    }, 400);
});

makeDraggable(updateWindow);
makeDraggable(document.getElementById('closeDialog'));

// Initial render
renderHistory();
