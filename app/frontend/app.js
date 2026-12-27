import { Studio3DViewer } from '/static/viewer3d.js';

const state = {
  activeTab: 'image',
  appState: null,
  uploadedCharPath: null,
  uploadedStylePath: null,
  generatedImagePath: null,
  generatedTransparentPath: null,
  lastPrompt: '',
  viewer: null,
  downloadPollTimer: null,
};

const $ = (id) => document.getElementById(id);

function showAlert(msg, kind = 'info') {
  const el = $('globalAlert');
  if (!msg) {
    el.classList.add('hidden');
    return;
  }
  el.textContent = msg;
  el.className = `alert-banner ${kind}`;
}

async function fetchJSON(url, opts = {}) {
  const res = await fetch(url, opts);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || `Request failed (${res.status})`);
  }
  return data;
}

function setTab(tab) {
  state.activeTab = tab;
  document.querySelectorAll('.tab-btn').forEach((b) => {
    const active = b.dataset.tab === tab;
    b.classList.toggle('active', active);
    b.setAttribute('aria-selected', active ? 'true' : 'false');
  });

  const isCreation = tab === 'image' || tab === 'text';
  $('studioWorkspace').classList.toggle('hidden', !isCreation);
  $('viewer3dSection').classList.toggle('hidden', tab !== 'viewer3d');
  $('historySection').classList.toggle('hidden', tab !== 'history');

  if (isCreation) {
    $('imageModeFields').classList.toggle('hidden', tab !== 'image');
    $('textModeFields').classList.toggle('hidden', tab !== 'text');
    updateCompareModeVisibility();
  } else if (tab === 'viewer3d') {
    ensureViewer();
    state.viewer.resize();
  } else if (tab === 'history') {
    loadHistory();
  }
}

function ensureViewer() {
  if (!state.viewer) {
    state.viewer = new Studio3DViewer($('threeCanvas'));
  }
}

function populateTiers() {
  const s = state.appState;
  if (!s) return;

  const sel2d = $('tierSelect');
  const prev2d = sel2d.value || s.recommended_2d_tier;
  sel2d.innerHTML = '';
  for (const t of Object.values(s.tiers_2d)) {
    const opt = document.createElement('option');
    opt.value = t.id;
    const tick = t.installed ? '✓ ' : '';
    opt.textContent = `${tick}${t.label} · ${t.total_size_gb} GB · ${t.quality_level}`;
    sel2d.appendChild(opt);
  }
  sel2d.value = prev2d in s.tiers_2d ? prev2d : s.recommended_2d_tier;
  renderSelected2DTierMeta();

  const sel3d = $('tier3dSelect');
  const prev3d = sel3d.value || s.recommended_3d_tier;
  sel3d.innerHTML = '';
  for (const t of Object.values(s.tiers_3d)) {
    const opt = document.createElement('option');
    opt.value = t.id;
    const tick = t.installed ? '✓ ' : '';
    opt.textContent = `${tick}${t.label} (${t.total_size_gb} GB)`;
    sel3d.appendChild(opt);
  }
  sel3d.value = prev3d in s.tiers_3d ? prev3d : s.recommended_3d_tier;

  renderModelsModal();
}

function renderSelected2DTierMeta() {
  const s = state.appState;
  if (!s) return;
  const t = s.tiers_2d[$('tierSelect').value];
  if (!t) return;
  $('tierMeta').textContent = `${t.model_name} · Need ${t.vram_label} · Speed: ${t.expected_speed} · Missing download: ${t.missing_size_gb} GB`;
  const chip = $('tierStatusChip');
  if (t.installed) {
    chip.textContent = '✓ Ready Offline';
    chip.className = 'tier-status-chip installed';
    $('downloadTierBtn').textContent = '✓ Models Installed';
    $('downloadTierBtn').disabled = true;
  } else {
    chip.textContent = `Needs ${t.missing_size_gb} GB`;
    chip.className = 'tier-status-chip';
    $('downloadTierBtn').textContent = `Download Tier (${t.missing_size_gb} GB)`;
    $('downloadTierBtn').disabled = false;
  }
}

function renderModelsModal() {
  const s = state.appState;
  if (!s) return;
  const container = $('modelsModalBody');
  container.innerHTML = '<h3>2D Character Generation Tiers</h3>';
  for (const t of Object.values(s.tiers_2d)) {
    const card = document.createElement('div');
    card.className = 'tier-card';
    card.innerHTML = `
      <div class="tier-card-top">
        <div>
          <strong>${t.installed ? '✓ ' : ''}${t.label}</strong> &mdash; ${t.model_name}
          <div class="helper-text">${t.description}</div>
          <div class="helper-text">Size: ${t.total_size_gb} GB · VRAM: ${t.vram_label} · Speed: ${t.expected_speed} · Quality: ${t.quality_level}</div>
        </div>
        <button class="btn-secondary btn-sm modal-dl-btn" data-type="2d" data-id="${t.id}" ${t.installed ? 'disabled' : ''}>
          ${t.installed ? '✓ Installed' : `Download (${t.missing_size_gb} GB)`}
        </button>
      </div>
    `;
    container.appendChild(card);
  }

  const h3 = document.createElement('h3');
  h3.textContent = 'Phase 2: 3D Mesh + Auto-Rigging Tiers (TRELLIS.2 + UniRig / A-Pose)';
  container.appendChild(h3);
  for (const t of Object.values(s.tiers_3d)) {
    const card = document.createElement('div');
    card.className = 'tier-card';
    card.innerHTML = `
      <div class="tier-card-top">
        <div>
          <strong>${t.installed ? '✓ ' : ''}${t.label}</strong> &mdash; ${t.model_name}
          <div class="helper-text">${t.description}</div>
          <div class="helper-text">Size: ${t.total_size_gb} GB · VRAM: ${t.vram_label} · Speed: ${t.expected_speed} · Output: ${t.quality_level}</div>
        </div>
        <button class="btn-secondary btn-sm modal-dl-btn" data-type="3d" data-id="${t.id}" ${t.installed ? 'disabled' : ''}>
          ${t.installed ? '✓ Installed' : `Download (${t.missing_size_gb} GB)`}
        </button>
      </div>
    `;
    container.appendChild(card);
  }

  container.querySelectorAll('.modal-dl-btn').forEach((btn) => {
    btn.addEventListener('click', () => startDownload(btn.dataset.type, btn.dataset.id));
  });
}

let comfyPollTimer = null;
let comfyRestarting = false;

function scheduleComfyPoll(delayMs) {
  clearTimeout(comfyPollTimer);
  comfyPollTimer = setTimeout(() => {
    refreshState().catch(() => {});
  }, delayMs);
}

function renderComfyOfflinePanel(s) {
  const panel = $('comfyOfflinePanel');
  const tailEl = $('comfyLogTail');
  const hdrRestartBtn = $('restartComfyBtn');
  if (!panel || !tailEl || !hdrRestartBtn) return;

  if (s.comfy_running) {
    comfyRestarting = false;
    panel.classList.add('hidden');
    hdrRestartBtn.classList.add('hidden');
    clearTimeout(comfyPollTimer);
    return;
  }

  hdrRestartBtn.classList.remove('hidden');
  hdrRestartBtn.disabled = comfyRestarting;
  $('restartComfyPanelBtn').disabled = comfyRestarting;
  panel.classList.remove('hidden');

  const lines = Array.isArray(s.comfy_log_tail) ? s.comfy_log_tail : [];
  if (lines.length > 0) {
    tailEl.textContent = lines.slice(-10).join('\n');
  } else {
    tailEl.textContent =
      'No log lines yet in logs/comfyui.log. Click "Restart ComfyUI" or run start.bat to launch it.';
  }
}

async function restartComfyUI() {
  if (comfyRestarting) return;
  comfyRestarting = true;
  const eng = $('engineBadge');
  eng.textContent = 'Starting ComfyUI...';
  eng.className = 'engine-pill offline';
  $('restartComfyBtn').disabled = true;
  $('restartComfyPanelBtn').disabled = true;
  showAlert('Restarting ComfyUI in a visible console window. Streaming logs to logs/comfyui.log...', 'info');

  try {
    await fetchJSON('/api/comfy/restart', { method: 'POST' });
  } catch (err) {
    comfyRestarting = false;
    $('restartComfyBtn').disabled = false;
    $('restartComfyPanelBtn').disabled = false;
    showAlert(err.message, 'error');
    return;
  }

  let attempts = 0;
  const pollRestart = async () => {
    attempts += 1;
    try {
      const s = await fetchJSON('/api/state');
      state.appState = s;
      if (s.comfy_running) {
        comfyRestarting = false;
        eng.textContent = 'ComfyUI Online';
        eng.className = 'engine-pill online';
        renderComfyOfflinePanel(s);
        showAlert('ComfyUI is Online and ready!', 'info');
        return;
      }
      renderComfyOfflinePanel(s);
    } catch {
      // Keep polling briefly while server responds
    }
    if (attempts < 45) {
      clearTimeout(comfyPollTimer);
      comfyPollTimer = setTimeout(pollRestart, 2000);
    } else {
      comfyRestarting = false;
      $('restartComfyBtn').disabled = false;
      $('restartComfyPanelBtn').disabled = false;
      eng.textContent = 'ComfyUI Offline';
      eng.className = 'engine-pill offline';
      showAlert('ComfyUI did not come online within 90s. Inspect logs/comfyui.log above.', 'error');
    }
  };
  clearTimeout(comfyPollTimer);
  comfyPollTimer = setTimeout(pollRestart, 1500);
}

async function refreshState() {
  const s = await fetchJSON('/api/state');
  state.appState = s;

  const hw = s.hardware;
  $('hwBadge').textContent = hw.has_nvidia_gpu
    ? `${hw.gpu_name} · ${hw.vram_total_gb} GB VRAM`
    : 'CPU / Preview Mode (No NVIDIA GPU)';

  const eng = $('engineBadge');
  if (s.comfy_running) {
    eng.textContent = 'ComfyUI Online';
    eng.className = 'engine-pill online';
  } else {
    eng.textContent = comfyRestarting ? 'Starting ComfyUI...' : 'ComfyUI Offline';
    eng.className = 'engine-pill offline';
  }

  renderComfyOfflinePanel(s);
  populateTiers();

  if (!s.comfy_running && !comfyRestarting) {
    scheduleComfyPoll(5000);
  }
}

async function startDownload(tierType, tierId) {
  try {
    await fetchJSON('/api/models/download', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ tier_type: tierType, tier_id: tierId }),
    });
    $('downloadBarWrap').classList.remove('hidden');
    $('cancelDownloadBtn').classList.remove('hidden');
    pollDownloadProgress();
  } catch (err) {
    showAlert(err.message, 'error');
  }
}

function pollDownloadProgress() {
  clearInterval(state.downloadPollTimer);
  state.downloadPollTimer = setInterval(async () => {
    try {
      const p = await fetchJSON('/api/models/progress');
      $('downloadBarFill').style.width = `${p.percent}%`;
      $('downloadBarText').textContent = `${p.message} (${p.percent}% · ${p.speed_mbps} MB/s · ETA ${p.eta_seconds}s)`;
      if (p.status === 'completed' || p.status === 'error' || p.status === 'cancelled') {
        clearInterval(state.downloadPollTimer);
        $('cancelDownloadBtn').classList.add('hidden');
        if (p.status === 'completed') {
          showAlert(p.message, 'info');
          await refreshState();
        } else {
          showAlert(p.message, 'warn');
        }
      }
    } catch {
      clearInterval(state.downloadPollTimer);
    }
  }, 650);
}

async function uploadFile(file, role) {
  const fd = new FormData();
  fd.append('file', file);
  fd.append('role', role);
  const res = await fetchJSON('/api/uploads', { method: 'POST', body: fd });
  return res.path;
}

function setBeforeImage(path) {
  state.uploadedCharPath = path;
  if (path) {
    $('charThumb').src = path;
    $('charThumb').classList.remove('hidden');
    $('charDropInner').classList.add('hidden');
    $('beforeImg').src = path;
    $('beforeImg').classList.remove('hidden');
    $('stagePlaceholder').classList.add('hidden');
  }
  updateCompareModeVisibility();
}

function setStyleImage(path) {
  state.uploadedStylePath = path;
  if (path) {
    $('styleThumb').src = path;
    $('styleThumb').classList.remove('hidden');
    $('styleDropInner').classList.add('hidden');
    $('clearStyleBtn').classList.remove('hidden');
  } else {
    $('styleThumb').classList.add('hidden');
    $('styleDropInner').classList.remove('hidden');
    $('clearStyleBtn').classList.add('hidden');
  }
}

function setGeneratedResult(imageUrl, transparentUrl = null) {
  state.generatedImagePath = imageUrl;
  state.generatedTransparentPath = transparentUrl;
  const displayUrl = ($('transparentBgCheck').checked && transparentUrl) ? transparentUrl : imageUrl;
  $('afterImg').src = displayUrl;
  $('afterLayer').classList.remove('hidden');
  $('stagePlaceholder').classList.add('hidden');

  $('savePngBtn').disabled = false;
  $('saveTransparentBtn').disabled = false;
  $('turnaroundBtn').disabled = false;
  $('make3dBtn').disabled = false;
  updateCompareModeVisibility();
}

function updateCompareModeVisibility() {
  const hasBefore = state.activeTab === 'image' && !!state.uploadedCharPath;
  const hasAfter = !!state.generatedImagePath;
  const compareMode = $('viewCompareBtn').classList.contains('active') && hasBefore && hasAfter;

  $('beforeImg').classList.toggle('hidden', !hasBefore);
  $('compareSlider').classList.toggle('hidden', !compareMode);
  $('compareDivider').classList.toggle('hidden', !compareMode);

  if (!hasAfter) {
    $('afterLayer').style.clipPath = 'inset(0 0 0 0)';
  } else if (compareMode) {
    const pct = Number($('compareSlider').value);
    $('afterLayer').style.clipPath = `inset(0 0 0 ${pct}%)`;
    $('compareDivider').style.left = `${pct}%`;
  } else {
    $('afterLayer').style.clipPath = 'inset(0 0 0 0)';
  }
}

function getCreatorTraits() {
  return {
    hair_style: $('hairStyleSelect').value,
    hair_color: $('hairColorInput').value.trim(),
    skin_color: $('skinColorInput').value.trim(),
    outfit_color: $('outfitColorInput').value.trim(),
    horns: $('hornsCheck').checked,
    tail: $('tailCheck').checked,
    species_lower: $('speciesLowerSelect').value,
  };
}

async function pollJob(jobId, onDone) {
  $('genProgressWrap').classList.remove('hidden');
  $('genProgressFill').style.width = '4%';
  $('genProgressText').textContent = 'Starting local GPU workflow...';

  while (true) {
    await new Promise((r) => setTimeout(r, 500));
    const j = await fetchJSON(`/api/jobs/${jobId}`);
    $('genProgressFill').style.width = `${j.percent}%`;
    $('genProgressText').textContent = j.message;
    if (j.notices && j.notices.length > 0) {
      showAlert(j.notices[j.notices.length - 1], 'warn');
    }
    if (j.status === 'completed') {
      $('genProgressWrap').classList.add('hidden');
      onDone(j.result);
      return;
    }
    if (j.status === 'error') {
      $('genProgressWrap').classList.add('hidden');
      throw new Error(j.error || 'Generation failed.');
    }
  }
}

async function runGeneration() {
  showAlert('');
  if (!$('lockSeedCheck').checked) {
    $('seedInput').value = Math.floor(Math.random() * 999999);
  }
  const seed = Number($('seedInput').value) || 42;
  const traits = getCreatorTraits();
  const tierId = $('tierSelect').value;
  const styleStrength = Number($('styleStrengthSlider').value) / 100.0;
  const transparentBg = $('transparentBgCheck').checked;

  $('generateBtn').disabled = true;
  $('applyEditsBtn').disabled = true;

  try {
    if (state.activeTab === 'image') {
      if (!state.uploadedCharPath) {
        throw new Error('Please upload a character photo or click "Use test character" first.');
      }
      const prompt = $('imageExtraPrompt').value.trim();
      state.lastPrompt = prompt;
      const { job_id } = await fetchJSON('/api/generate/image', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          input_image_path: state.uploadedCharPath,
          prompt,
          tier_id: tierId,
          seed,
          style_strength: styleStrength,
          keep_original: Number($('keepOriginalSlider').value) / 100.0,
          style_image_path: state.uploadedStylePath,
          transparent_bg: transparentBg,
          ...traits,
        }),
      });
      await pollJob(job_id, (res) => {
        setGeneratedResult(res.files.image, res.files.transparent || null);
        showAlert('Character converted to Low-Poly style!', 'info');
      });
    } else {
      const prompt = $('textPromptInput').value.trim();
      if (!prompt) throw new Error('Please describe your character first.');
      state.lastPrompt = prompt;
      const { job_id } = await fetchJSON('/api/generate/text', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          prompt,
          tier_id: tierId,
          seed,
          style_strength: styleStrength,
          style_image_path: state.uploadedStylePath,
          enforce_apose: $('enforceAposeCheck').checked,
          transparent_bg: transparentBg,
          ...traits,
        }),
      });
      await pollJob(job_id, (res) => {
        setGeneratedResult(res.files.image, res.files.transparent || null);
        showAlert('Low-Poly character generated in A-pose!', 'info');
      });
    }
  } catch (err) {
    showAlert(err.message, 'error');
  } finally {
    $('generateBtn').disabled = false;
    $('applyEditsBtn').disabled = false;
  }
}

async function runTurnaround() {
  if (!state.generatedImagePath) return;
  showAlert('');
  $('turnaroundBtn').disabled = true;
  try {
    const traits = getCreatorTraits();
    const { job_id } = await fetchJSON('/api/generate/turnaround', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        character_image_path: state.generatedImagePath,
        prompt: state.lastPrompt || $('textPromptInput').value.trim() || 'low poly character',
        tier_id: $('tierSelect').value,
        seed: Number($('seedInput').value) || 42,
        transparent_bg: $('transparentBgCheck').checked,
        ...traits,
      }),
    });
    await pollJob(job_id, (res) => {
      $('turnFrontImg').src = res.files.front;
      $('turnSideImg').src = res.files.side;
      $('turnBackImg').src = res.files.back;
      $('downloadSheetLink').href = res.files.sheet;
      $('turnaroundSection').classList.remove('hidden');
      showAlert('Front / Side / Back turnaround ready!', 'info');
    });
  } catch (err) {
    showAlert(err.message, 'error');
  } finally {
    $('turnaroundBtn').disabled = false;
  }
}

async function runMake3D() {
  if (!state.generatedImagePath) return;
  showAlert('');
  $('make3dBtn').disabled = true;
  try {
    const { job_id } = await fetchJSON('/api/generate/3d', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        character_image_path: state.generatedImagePath,
        tier_3d_id: $('tier3dSelect').value,
        seed: Number($('seedInput').value) || 42,
      }),
    });
    await pollJob(job_id, async (res) => {
      setTab('viewer3d');
      await displayGLBResult(res.files.glb, res.metadata.stats);
      showAlert('3D GLB rigged with Idle & Walk animations!', 'info');
    });
  } catch (err) {
    showAlert(err.message, 'error');
  } finally {
    $('make3dBtn').disabled = false;
  }
}

async function displayGLBResult(glbUrl, stats) {
  ensureViewer();
  await state.viewer.loadGLB(glbUrl);
  $('viewerModelBadge').textContent = stats.godot_ready ? 'Godot-Ready Rigged GLB' : 'GLB Loaded';
  $('downloadGlbLink').href = glbUrl;
  $('downloadGlbLink').classList.remove('hidden');
  $('glbStatsList').innerHTML = `
    <dt>Status</dt><dd>${stats.godot_ready ? '✓ Godot-Ready' : 'Check warnings'}</dd>
    <dt>Triangles</dt><dd>${stats.triangles?.toLocaleString() || '—'}</dd>
    <dt>Humanoid Bones</dt><dd>${stats.bones || '—'}</dd>
    <dt>Animations</dt><dd>${(stats.animations || []).join(', ') || 'None'}</dd>
    <dt>Compression</dt><dd>${stats.uncompressed ? 'None (Uncompressed)' : 'Compressed'}</dd>
    <dt>Rigging Engine</dt><dd>${stats.rig_method || 'Auto-Rig'}</dd>
  `;
}

async function downloadCurrentPNG(transparent) {
  if (!state.generatedImagePath) return;
  let url = state.generatedImagePath;
  if (transparent) {
    if (!state.generatedTransparentPath) {
      const res = await fetchJSON('/api/export/transparent', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ image_path: state.generatedImagePath }),
      });
      state.generatedTransparentPath = res.path;
    }
    url = state.generatedTransparentPath;
  }
  const a = document.createElement('a');
  a.href = url;
  a.download = transparent ? 'lowpoly_character_transparent.png' : 'lowpoly_character.png';
  a.click();
}

async function loadHistory() {
  const data = await fetchJSON('/api/history');
  const grid = $('historyGrid');
  grid.innerHTML = '';
  if (!data.items.length) {
    grid.innerHTML = '<p class="helper-text">No characters saved yet. Generate one in Image or Text mode!</p>';
    return;
  }
  for (const item of data.items) {
    const card = document.createElement('div');
    card.className = 'history-item';
    const thumb = item.files.image || item.files.sheet || item.files.preview || '';
    const imgHtml = thumb
      ? `<img src="${thumb}" alt="Saved character ${item.id}" />`
      : `<div style="height:190px;display:flex;align-items:center;justify-content:center;background:#ebe6dc;border-radius:8px;font-weight:700;">3D Rigged GLB</div>`;
    const actionBtn = item.files.glb
      ? `<button class="btn-primary btn-sm open-3d-hist">Open in 3D Viewer</button>`
      : `<button class="btn-secondary btn-sm open-2d-hist">Load in Studio</button>`;
    card.innerHTML = `
      ${imgHtml}
      <strong>${item.kind.toUpperCase()} · ${item.id.slice(0, 15)}</strong>
      <div class="meta">${item.created_at}</div>
      ${actionBtn}
    `;
    const glbBtn = card.querySelector('.open-3d-hist');
    if (glbBtn) {
      glbBtn.addEventListener('click', async () => {
        setTab('viewer3d');
        await displayGLBResult(item.files.glb, item.metadata.stats || {});
      });
    }
    const imgBtn = card.querySelector('.open-2d-hist');
    if (imgBtn) {
      imgBtn.addEventListener('click', () => {
        setTab('text');
        setGeneratedResult(item.files.image || item.files.sheet, item.files.transparent || null);
      });
    }
    grid.appendChild(card);
  }
}

function wireEvents() {
  document.querySelectorAll('.tab-btn').forEach((btn) => {
    btn.addEventListener('click', () => setTab(btn.dataset.tab));
  });

  $('tierSelect').addEventListener('change', renderSelected2DTierMeta);
  $('downloadTierBtn').addEventListener('click', () => startDownload('2d', $('tierSelect').value));
  $('cancelDownloadBtn').addEventListener('click', () => fetchJSON('/api/models/cancel', { method: 'POST' }));
  $('openModelsBtn').addEventListener('click', () => $('modelsModal').showModal());
  $('closeModelsBtn').addEventListener('click', () => $('modelsModal').close());
  $('restartComfyBtn')?.addEventListener('click', restartComfyUI);
  $('restartComfyPanelBtn')?.addEventListener('click', restartComfyUI);
  $('refreshComfyStatusBtn')?.addEventListener('click', () => {
    refreshState().catch((err) => showAlert(err.message, 'error'));
  });

  $('charFileInput').addEventListener('change', async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const path = await uploadFile(file, 'character');
      setBeforeImage(path);
    } catch (err) {
      showAlert(err.message, 'error');
    }
  });

  $('loadSampleInputBtn').addEventListener('click', () => {
    if (state.appState?.samples?.character_input) {
      setBeforeImage(state.appState.samples.character_input);
      if (state.appState.samples.style_ref) {
        setStyleImage(state.appState.samples.style_ref);
      }
      showAlert('Loaded sample character image & low-poly style reference.', 'info');
    }
  });

  $('styleFileInput').addEventListener('change', async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const path = await uploadFile(file, 'style_ref');
      setStyleImage(path);
    } catch (err) {
      showAlert(err.message, 'error');
    }
  });

  $('clearStyleBtn').addEventListener('click', () => setStyleImage(null));

  $('keepOriginalSlider').addEventListener('input', (e) => {
    $('keepOriginalVal').textContent = `${e.target.value}%`;
  });
  $('styleStrengthSlider').addEventListener('input', (e) => {
    $('styleStrengthVal').textContent = `${e.target.value}%`;
  });

  document.querySelectorAll('.chip-btn').forEach((c) => {
    c.addEventListener('click', () => {
      $('textPromptInput').value = c.dataset.prompt;
    });
  });

  $('randomSeedBtn').addEventListener('click', () => {
    $('seedInput').value = Math.floor(Math.random() * 999999);
  });

  $('generateBtn').addEventListener('click', runGeneration);
  $('applyEditsBtn').addEventListener('click', () => {
    $('lockSeedCheck').checked = true;
    runGeneration();
  });

  $('compareSlider').addEventListener('input', updateCompareModeVisibility);
  $('viewCompareBtn').addEventListener('click', () => {
    $('viewCompareBtn').classList.add('active');
    $('viewAfterBtn').classList.remove('active');
    updateCompareModeVisibility();
  });
  $('viewAfterBtn').addEventListener('click', () => {
    $('viewAfterBtn').classList.add('active');
    $('viewCompareBtn').classList.remove('active');
    updateCompareModeVisibility();
  });
  $('checkerBgToggle').addEventListener('change', (e) => {
    $('compareContainer').classList.toggle('checker', e.target.checked);
  });

  $('savePngBtn').addEventListener('click', () => downloadCurrentPNG(false));
  $('saveTransparentBtn').addEventListener('click', () => downloadCurrentPNG(true));
  $('turnaroundBtn').addEventListener('click', runTurnaround);
  $('make3dBtn').addEventListener('click', runMake3D);

  $('testSample3dBtn').addEventListener('click', async () => {
    $('testSample3dBtn').disabled = true;
    try {
      const rec = await fetchJSON('/api/demo/rig-sample', { method: 'POST' });
      await displayGLBResult(rec.files.glb, rec.metadata.stats);
      showAlert('Sample faceted low-poly mesh rigged and animated with Idle & Walk clips!', 'info');
    } catch (err) {
      showAlert(err.message, 'error');
    } finally {
      $('testSample3dBtn').disabled = false;
    }
  });

  $('playIdleBtn').addEventListener('click', () => state.viewer?.playClip('Idle'));
  $('playWalkBtn').addEventListener('click', () => state.viewer?.playClip('Walk'));
  $('poseRestBtn').addEventListener('click', () => state.viewer?.stopToRestPose());
  $('toggleWireframeBtn').addEventListener('click', () => state.viewer?.toggleWireframe());
  $('toggleSkeletonBtn').addEventListener('click', () => state.viewer?.toggleSkeleton());
  $('refreshHistoryBtn').addEventListener('click', loadHistory);
}

wireEvents();
refreshState().catch((err) => showAlert(err.message, 'error'));
