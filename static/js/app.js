// ---------------------------------------------------------------------------
// FRONTEND APPLICATION v2
// ---------------------------------------------------------------------------

let analyzedLinks = [];
let activeTabIndex = 0;
let currentTaskId = null;
let pollInterval = null;
let currentFolder = '';

function $(id) { return document.getElementById(id); }

const els = {
    urls: $('urls'),
    btnAnalyze: $('btnAnalyze'),
    urlTabs: $('urlTabs'),
    infoSection: $('infoSection'),
    optionsSection: $('optionsSection'),
    progressSection: $('progressSection'),
    errorMessage: $('errorMessage'),
    errorText: $('errorText'),
    thumb: $('thumb'),
    vTitle: $('vTitle'),
    vChannel: $('vChannel'),
    vDuration: $('vDuration'),
    vDate: $('vDate'),
    modeInputs: document.querySelectorAll('input[name="mode"]'),
    formatSelect: $('formatSelect'),
    audioExtRow: $('audioExtRow'),
    audioExt: $('audioExt'),
    ffmpegNotice: $('ffmpegNotice'),
    folderPath: $('folderPath'),
    btnFolder: $('btnFolder'),
    btnDownload: $('btnDownload'),
    progressBar: $('progressBar'),
    progressText: $('progressText'),
    progressMessage: $('progressMessage'),
    speedText: $('speedText'),
    etaText: $('etaText'),
    btnHistory: $('btnHistory'),
    historyModal: $('historyModal'),
    btnCloseHistory: $('btnCloseHistory'),
    historyList: $('historyList'),
    updateStatus: $('updateStatus'),
    updateModal: $('updateModal'),
    btnCloseUpdate: $('btnCloseUpdate'),
    updateInfo: $('updateInfo'),
    btnDoUpdate: $('btnDoUpdate'),
};

// ---------------------------------------------------------------------------
// Initialization
// ---------------------------------------------------------------------------

async function init() {
    setupListeners();
    try {
        await loadConfig();
    } catch (e) {
        showError('No se pudo conectar con el servidor.');
        console.error('Config error:', e);
    }
    try { await loadHistory(); } catch (e) {}
    checkForUpdates();
}

async function loadConfig() {
    const res = await fetch('/api/config');
    if (!res.ok) throw new Error('HTTP ' + res.status);
    const data = await res.json();
    currentFolder = data.folder || '';
    els.folderPath.value = currentFolder;
    if (data.ffmpeg_available) {
        els.ffmpegNotice.classList.add('hidden');
    } else {
        els.ffmpegNotice.classList.remove('hidden');
    }
}

function setupListeners() {
    els.btnAnalyze.addEventListener('click', analyzeVideo);
    els.btnDownload.addEventListener('click', startDownload);
    els.btnFolder.addEventListener('click', pickFolderNative);
    els.btnHistory.addEventListener('click', function() {
        loadHistory();
        els.historyModal.classList.remove('hidden');
    });
    if (els.btnCloseHistory) {
        els.btnCloseHistory.addEventListener('click', function() {
            els.historyModal.classList.add('hidden');
        });
    }
    if (els.historyModal) {
        els.historyModal.addEventListener('click', function(e) {
            if (e.target === els.historyModal) els.historyModal.classList.add('hidden');
        });
    }
    if (els.btnCloseUpdate) {
        els.btnCloseUpdate.addEventListener('click', function() {
            els.updateModal.classList.add('hidden');
        });
    }
    if (els.updateModal) {
        els.updateModal.addEventListener('click', function(e) {
            if (e.target === els.updateModal) els.updateModal.classList.add('hidden');
        });
    }
    if (els.btnDoUpdate) {
        els.btnDoUpdate.addEventListener('click', doUpdate);
    }
    document.addEventListener('keydown', function(e) {
        if (e.key === 'Escape') {
            if (els.historyModal && !els.historyModal.classList.contains('hidden'))
                els.historyModal.classList.add('hidden');
            if (els.updateModal && !els.updateModal.classList.contains('hidden'))
                els.updateModal.classList.add('hidden');
        }
    });
    els.modeInputs.forEach(function(inp) {
        inp.addEventListener('change', function() {
            updateModeUI();
            renderActiveFormats();
        });
    });
}

function updateModeUI() {
    var mode = getSelectedMode();
    els.modeInputs.forEach(function(inp) {
        var label = inp.closest('.radio-label');
        if (label) {
            label.classList.toggle('active', inp.value === mode);
        }
    });
    els.audioExtRow.classList.toggle('hidden', mode !== 'audio_only');
}

function getSelectedMode() {
    var checked = document.querySelector('input[name="mode"]:checked');
    return checked ? checked.value : 'video_audio';
}

// ---------------------------------------------------------------------------
// URL Tabs
// ---------------------------------------------------------------------------

function renderUrlTabs() {
    els.urlTabs.innerHTML = '';
    if (analyzedLinks.length <= 1) {
        els.urlTabs.classList.add('hidden');
        return;
    }
    els.urlTabs.classList.remove('hidden');
    analyzedLinks.forEach(function(link, i) {
        var btn = document.createElement('button');
        btn.className = 'url-tab' + (i === activeTabIndex ? ' active' : '');
        btn.textContent = (i + 1);
        btn.title = link.title || link.url;
        btn.addEventListener('click', function() {
            activeTabIndex = i;
            renderUrlTabs();
            renderActiveInfo();
            renderActiveFormats();
        });
        els.urlTabs.appendChild(btn);
    });
}

function renderActiveInfo() {
    var link = analyzedLinks[activeTabIndex];
    if (!link || !link.info) return;
    var d = link.info;
    if (d.thumbnail) els.thumb.src = d.thumbnail;
    else els.thumb.src = '';
    els.thumb.alt = d.title || 'Miniatura';
    els.vTitle.textContent = d.title || 'Sin titulo';
    els.vChannel.textContent = d.channel || 'Desconocido';
    els.vDuration.textContent = d.duration ? fmtDuration(d.duration) : '';
    els.vDate.textContent = d.upload_date || '';
    els.infoSection.classList.remove('hidden');
    els.optionsSection.classList.remove('hidden');
    els.progressSection.classList.add('hidden');
}

function renderActiveFormats() {
    var link = analyzedLinks[activeTabIndex];
    if (!link || !link.formats) return;
    var mode = getSelectedMode();
    var list = [];
    if (mode === 'video_audio') list = link.formats.video_audio || [];
    else if (mode === 'video_only') list = link.formats.video_only || [];
    else list = link.formats.audio_only || [];

    els.formatSelect.innerHTML = '';
    if (!list || list.length === 0) {
        var opt = document.createElement('option');
        opt.textContent = 'No hay formatos disponibles';
        els.formatSelect.appendChild(opt);
        els.formatSelect.disabled = true;
    } else {
        els.formatSelect.disabled = false;
        for (var i = 0; i < list.length; i++) {
            var f = list[i];
            var opt = document.createElement('option');
            opt.value = f.format_id;
            var sizeStr = f.filesize && f.filesize > 0 ? ' ~' + formatBytes(f.filesize) : '';
            opt.textContent = f.label + sizeStr;
            els.formatSelect.appendChild(opt);
        }
    }

    if (link.selectedFormatId) {
        els.formatSelect.value = link.selectedFormatId;
    }

    els.formatSelect.onchange = function() {
        analyzedLinks[activeTabIndex].selectedFormatId = els.formatSelect.value;
    };
}

// ---------------------------------------------------------------------------
// Analyze
// ---------------------------------------------------------------------------

async function analyzeVideo() {
    hideError();
    var raw = els.urls.value.trim();
    var urls = raw.split('\n').map(function(u) { return u.trim(); }).filter(function(u) { return u.length > 0; });

    if (!urls.length) {
        showError('Ingresa al menos una URL');
        return;
    }

    if (urls.length > 7) {
        showError('Maximo 7 URLs');
        return;
    }

    els.btnAnalyze.disabled = true;
    els.btnAnalyze.textContent = 'Analizando...';
    analyzedLinks = [];
    activeTabIndex = 0;

    for (var i = 0; i < urls.length; i++) {
        try {
            var res = await fetch('/api/info', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ url: urls[i] })
            });
            var data = await res.json();
            if (data.error) {
                analyzedLinks.push({ url: urls[i], info: null, formats: null, error: data.error });
            } else {
                analyzedLinks.push({ url: urls[i], info: data, formats: data.formats, selectedFormatId: null });
            }
        } catch (e) {
            analyzedLinks.push({ url: urls[i], info: null, formats: null, error: e.message });
        }
    }

    els.btnAnalyze.disabled = false;
    els.btnAnalyze.textContent = 'Analizar';

    renderUrlTabs();
    renderActiveInfo();
    renderActiveFormats();
    hideError();
    els.optionsSection.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
}

// ---------------------------------------------------------------------------
// Folder selection
// ---------------------------------------------------------------------------

async function pickFolderNative() {
    hideError();
    if (window.pywebview && window.pywebview.api) {
        try {
            var folder = await window.pywebview.api.pick_folder();
            if (folder) {
                currentFolder = folder;
                els.folderPath.value = currentFolder;
            }
        } catch (e) {
            console.error('pywebview picker error:', e);
        }
        return;
    }
    var manual = prompt('Ruta de carpeta de descargas:', currentFolder || '');
    if (manual && manual !== currentFolder) {
        return await setFolderManual(manual);
    }
    return false;
}

async function setFolderManual(path) {
    hideError();
    try {
        var res = await fetch('/api/config', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ folder: path })
        });
        var data = await res.json();
        if (data.success) {
            currentFolder = data.folder;
            els.folderPath.value = currentFolder;
        } else {
            showError('Carpeta no valida');
        }
    } catch (e) {
        showError('Error guardando carpeta');
    }
}

// ---------------------------------------------------------------------------
// Download
// ---------------------------------------------------------------------------

async function startDownload() {
    hideError();
    var raw = els.urls.value.trim();
    if (!raw) { showError('Ingresa URLs'); return; }

    var mode = getSelectedMode();
    var audioExt = els.audioExt.value;

    var perUrlFormats = {};
    analyzedLinks.forEach(function(link) {
        if (link.selectedFormatId) {
            perUrlFormats[link.url] = link.selectedFormatId;
        }
    });

    els.progressSection.classList.remove('hidden');
    setProgress(0, 'Iniciando...', 0, 0);
    els.btnDownload.disabled = true;
    els.btnDownload.textContent = 'Descargando...';

    try {
        var res = await fetch('/api/download', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                urls: raw,
                mode: mode,
                audio_ext: audioExt,
                folder: currentFolder,
                per_url_formats: perUrlFormats
            })
        });

        if (!res.ok) {
            var errorData = await res.json().catch(function() { return {}; });
            showError(errorData.error || 'Error al iniciar descarga');
            els.btnDownload.disabled = false;
            els.btnDownload.textContent = 'Descargar';
            return;
        }

        var data = await res.json();
        if (data.error) {
            showError(data.error);
            els.btnDownload.disabled = false;
            els.btnDownload.textContent = 'Descargar';
            return;
        }

        currentTaskId = data.task_id;
        startPolling();
    } catch (e) {
        showError('Error: ' + e.message);
        els.btnDownload.disabled = false;
        els.btnDownload.textContent = 'Descargar';
    }
}

function startPolling() {
    if (pollInterval) clearInterval(pollInterval);
    pollInterval = setInterval(async function() {
        if (!currentTaskId) return;
        try {
            var res = await fetch('/api/progress/' + currentTaskId);
            if (!res.ok) return;
            var p = await res.json();

            if (p.status === 'error') {
                clearInterval(pollInterval);
                pollInterval = null;
                setProgress(0, 'Error', 0, 0);
                showError(p.error || 'Error durante la descarga');
                els.btnDownload.disabled = false;
                els.btnDownload.textContent = 'Descargar';
                return;
            }

            var pct = p.percent || 0;
            var msg = p.message || '';
            if (p.current && p.total && !msg) msg = p.current + '/' + p.total;
            else if (!msg) msg = 'Descargando...';
            setProgress(pct, msg, p.speed, p.eta);

            if (p.done) {
                clearInterval(pollInterval);
                pollInterval = null;
                setProgress(100, 'Completado', 0, 0);
                els.btnDownload.disabled = false;
                els.btnDownload.textContent = 'Descargar';
                loadHistory();
            }
        } catch (e) {
            console.error('Poll error:', e);
        }
    }, 800);
}

function setProgress(pct, msg, speed, eta) {
    els.progressBar.style.width = Math.min(pct, 100) + '%';
    els.progressText.textContent = Math.round(pct) + '%';
    els.progressMessage.textContent = msg;
    els.speedText.textContent = (speed && speed > 0) ? formatBytes(speed) + '/s' : '0 KB/s';
    els.etaText.textContent = (eta && eta > 0) ? fmtTime(eta) : '--';
}

// ---------------------------------------------------------------------------
// History
// ---------------------------------------------------------------------------

async function loadHistory() {
    try {
        var res = await fetch('/api/history');
        if (!res.ok) return;
        var data = await res.json();
        var list = els.historyList;
        if (!data.history || data.history.length === 0) {
            list.innerHTML = '<p class="empty">No hay descargas recientes</p>';
            return;
        }
        var html = '';
        for (var i = 0; i < data.history.length; i++) {
            var h = data.history[i];
            html += '<div class="history-item">' +
                '<div class="history-item-info">' +
                    '<div class="history-item-title" title="' + escapeHtml(h.title) + '">' + escapeHtml(h.title) + '</div>' +
                    '<div class="history-item-meta">' + escapeHtml(h.date) + ' &middot; ' + escapeHtml(h.size_readable) + '</div>' +
                '</div>' +
                '<a href="/downloads/' + encodeURIComponent(h.filename) + '" class="history-item-btn" download>Abrir</a>' +
            '</div>';
        }
        list.innerHTML = html;
    } catch (e) {}
}

// ---------------------------------------------------------------------------
// Update check
// ---------------------------------------------------------------------------

async function checkForUpdates() {
    if (!els.updateStatus) return;
    try {
        var res = await fetch('/api/update/check');
        if (!res.ok) return;
        var data = await res.json();
        if (data.update_available) {
            els.updateStatus.textContent = 'Update v' + data.latest_version;
            els.updateStatus.className = 'update-status update-available';
            els.updateStatus.title = 'Hay una nueva version disponible';
            els.updateStatus.onclick = function() { showUpdateModal(data); };
        } else {
            els.updateStatus.textContent = 'Updated';
            els.updateStatus.className = 'update-status update-ok';
            els.updateStatus.onclick = null;
        }
    } catch (e) {
        els.updateStatus.textContent = '';
        els.updateStatus.className = 'update-status';
    }
}

function showUpdateModal(data) {
    if (!els.updateModal) return;
    els.updateInfo.innerHTML =
        '<p>Version actual: <strong>v' + data.current_version + '</strong></p>' +
        '<p>Version nueva: <strong>v' + data.latest_version + '</strong></p>' +
        (data.changelog ? '<div class="update-changelog">' + escapeHtml(data.changelog) + '</div>' : '');
    els.updateModal.classList.remove('hidden');
    els.updateModal._downloadUrl = data.download_url;
}

async function doUpdate() {
    var url = els.updateModal._downloadUrl;
    if (!url) return;
    els.btnDoUpdate.disabled = true;
    els.btnDoUpdate.textContent = 'Descargando...';
    try {
        var res = await fetch('/api/update/apply', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ download_url: url })
        });
        var data = await res.json();
        if (data.success) {
            els.updateInfo.innerHTML = '<p class="update-success">' + escapeHtml(data.message) + '</p>';
            els.btnDoUpdate.textContent = 'Completado';
            setTimeout(function() { checkForUpdates(); }, 1000);
        } else {
            showError(data.error || 'Error durante la actualizacion');
            els.btnDoUpdate.disabled = false;
            els.btnDoUpdate.textContent = 'Reintentar';
        }
    } catch (e) {
        showError('Error: ' + e.message);
        els.btnDoUpdate.disabled = false;
        els.btnDoUpdate.textContent = 'Reintentar';
    }
}

// ---------------------------------------------------------------------------
// Error display
// ---------------------------------------------------------------------------

function showError(msg) {
    if (!els.errorText || !els.errorMessage) return;
    els.errorText.textContent = msg;
    els.errorMessage.classList.remove('hidden');
    if (window._errorTimer) clearTimeout(window._errorTimer);
    window._errorTimer = setTimeout(function() {
        if (els.errorMessage) els.errorMessage.classList.add('hidden');
    }, 8000);
}

function hideError() {
    if (!els.errorMessage) return;
    els.errorMessage.classList.add('hidden');
    if (window._errorTimer) clearTimeout(window._errorTimer);
}

// ---------------------------------------------------------------------------
// Formatting helpers
// ---------------------------------------------------------------------------

function fmtDuration(seconds) {
    if (!seconds) return '';
    var m = Math.floor(seconds / 60);
    var s = Math.floor(seconds % 60);
    var h = Math.floor(m / 60);
    if (h > 0) return h + ':' + String(m % 60).padStart(2, '0') + ':' + String(s).padStart(2, '0');
    return m + ':' + String(s).padStart(2, '0');
}

function formatBytes(bytes) {
    if (!bytes || bytes === 0) return '0 B';
    var k = 1024;
    var sizes = ['B', 'KB', 'MB', 'GB'];
    var i = Math.floor(Math.log(bytes) / Math.log(k));
    if (i >= sizes.length) i = sizes.length - 1;
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
}

function fmtTime(seconds) {
    if (!seconds || seconds <= 0) return '--';
    var m = Math.floor(seconds / 60);
    var s = Math.floor(seconds % 60);
    return m > 0 ? m + 'm ' + s + 's' : s + 's';
}

function escapeHtml(text) {
    if (!text) return '';
    var div = document.createElement('div');
    div.appendChild(document.createTextNode(String(text)));
    return div.innerHTML;
}

init();
