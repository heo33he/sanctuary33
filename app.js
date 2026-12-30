/* 샘터 — SANCTUARY v0.3
   feed.json → 한 화면 = 한 장면. 16:9 시네마 프레임 · 라이트박스 · AD_SLOT 예약 · 셔플 · ♡ 저장 · Hex 복사 · 라이트/다크.
   v0.3: 1080p 컬러 무음 루프 영상(kind: 'video') — muted loop playsinline autoplay, 화면 벗어나면 자동 일시정지. */
(() => {
  'use strict';

  const LS_SAVED = 'sanctuary.saved.v2';
  const LS_THEME = 'sanctuary.theme.v2';
  const AD_EVERY = 8;
  const REDUCED = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  const $ = (sel, root = document) => root.querySelector(sel);

  const state = {
    map: new Map(),
    order: [],
    view: 'all', // 'all' | 'saved'
    saved: new Set(readSaved()),
  };

  let io = null;
  let toastTimer = 0;
  let lastFocus = null;
  let lbVideoSec = null;

  function readSaved() {
    try {
      const v = JSON.parse(localStorage.getItem(LS_SAVED) || '[]');
      return Array.isArray(v) ? v.filter((x) => typeof x === 'string') : [];
    } catch (_) {
      return [];
    }
  }

  function writeSaved() {
    try {
      localStorage.setItem(LS_SAVED, JSON.stringify([...state.saved]));
    } catch (_) { /* private mode: 조용히 무시 */ }
  }

  const pad2 = (n) => String(n).padStart(2, '0');
  const esc = (s) => String(s == null ? '' : s)
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;').replace(/'/g, '&#39;');

  /* ── 테마 ─────────────────────────────── */
  function applyTheme(theme) {
    const t = theme === 'dark' ? 'dark' : 'light';
    document.documentElement.dataset.theme = t;
    const meta = $('#meta-theme');
    if (meta) meta.setAttribute('content', t === 'light' ? '#F6F5F1' : '#0D0D0F');
    try { localStorage.setItem(LS_THEME, t); } catch (_) {}
  }

  /* ── 토스트 ───────────────────────────── */
  function toast(text) {
    const el = $('#toast');
    if (!el) return;
    el.textContent = text;
    el.classList.add('show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.remove('show'), 1400);
  }

  /* ── Hex 복사 ─────────────────────────── */
  async function copyHex(hex, chipEl) {
    const value = String(hex || '').toLowerCase();
    let ok = false;
    try {
      if (navigator.clipboard && window.isSecureContext) {
        await navigator.clipboard.writeText(value);
        ok = true;
      }
    } catch (_) { ok = false; }
    if (!ok) {
      try {
        const ta = document.createElement('textarea');
        ta.value = value;
        ta.setAttribute('readonly', '');
        ta.style.cssText = 'position:fixed;top:-1000px;left:-1000px;opacity:0';
        document.body.appendChild(ta);
        ta.select();
        ok = document.execCommand('copy');
        document.body.removeChild(ta);
      } catch (_) { ok = false; }
    }
    toast(ok ? `${value} 복사됨` : value);
    if (chipEl) {
      chipEl.classList.add('copied');
      setTimeout(() => chipEl.classList.remove('copied'), 700);
    }
  }

  /* ── 장면 DOM ─────────────────────────── */
  function buildScene(item, index, total) {
    const sec = document.createElement('section');
    sec.className = 'scene';
    sec.dataset.id = item.id;
    sec.id = `scene-${item.id}`;
    sec.setAttribute('aria-label', item.title || '');

    const dim = item.width && item.height ? ` width="${item.width}" height="${item.height}"` : '';
    const pos = item.pos || '50% 50%';
    const isVideo = item.kind === 'video';
    if (isVideo) sec.classList.add('is-video');

    const chips = (item.palette || []).slice(0, 4).map((hex) =>
      `<button class="chip" type="button" data-hex="${esc(hex)}" style="--c:${esc(hex)}" aria-label="${esc(hex)} 값 복사"></button>`
    ).join('');

    const isSaved = state.saved.has(item.id);

    const media = isVideo
      ? `<video class="clip" muted loop playsinline${REDUCED ? '' : ' autoplay'} preload="metadata" poster="${esc(item.poster || '')}" aria-label="${esc(item.title || '')}"${dim}><source src="${esc(item.src)}" type="video/mp4"></video>
          <span class="vbadge" aria-hidden="true"><i></i>LOOP${item.duration ? ' · ' + esc(item.duration) : ''}</span>`
      : `<img class="photo" src="${esc(item.src)}" alt="${esc(item.title || '')}" loading="lazy" decoding="async"${dim}>`;

    sec.innerHTML = `
      <div class="stage">
        <button class="frame" type="button" style="--pos:${esc(pos)}" aria-label="원본 크기로 보기 — ${esc(item.title || '')}">
          ${media}
        </button>
      </div>
      <div class="caption">
        <span class="idx" aria-hidden="true"><span class="cur">${pad2(index)}</span><span class="slash">/</span><span class="tot">${pad2(total)}</span></span>
        <span class="chips" role="group" aria-label="대표 색상">${chips}</span>
        <a class="credit" href="${esc(item.link)}" target="_blank" rel="noopener noreferrer">${esc(item.credit)}</a>
        <button class="like" type="button" aria-label="저장" aria-pressed="${isSaved}">${isSaved ? '♥' : '♡'}</button>
      </div>`;

    return sec;
  }

  /* ── 광고 예약 슬롯 DOM ───────────────── */
  function buildAdSlot(index, total) {
    const sec = document.createElement('section');
    sec.className = 'ad-slot';
    sec.dataset.ad = String(index);
    sec.setAttribute('aria-label', '광고 예약 영역');
    sec.innerHTML = `
      <div class="ad-inner">
        <div class="ad-meta"><span>Advertisement</span><span class="ad-no">${pad2(index)} / ${pad2(total)}</span></div>
        <div class="ad-box">
          <div class="ad-line"><span class="ad-tag">AD</span><span class="ad-dot" aria-hidden="true">·</span><span class="ad-name">Sponsor space</span></div>
          <p class="ad-sub">RESERVED · 970 × 250</p>
        </div>
      </div>`;
    return sec;
  }

  function wireScene(sec) {
    const img = sec.querySelector('img.photo');
    if (img) {
      if (img.complete && img.naturalWidth > 0) img.classList.add('loaded');
      else img.addEventListener('load', () => img.classList.add('loaded'), { once: true });
      img.addEventListener('error', () => img.classList.add('loaded'), { once: true });
    }
    const vid = sec.querySelector('video.clip');
    if (vid) {
      const show = () => vid.classList.add('loaded');
      if (vid.readyState >= 2) show();
      else vid.addEventListener('loadeddata', show, { once: true });
      vid.addEventListener('canplay', show, { once: true });
      vid.addEventListener('error', show, { once: true });
    }
  }

  function ensureObserver() {
    if (io) return io;
    io = new IntersectionObserver((entries) => {
      for (const entry of entries) {
        const sec = entry.target;
        const r = entry.intersectionRatio;
        if (entry.isIntersecting && r >= 0.45) {
          sec.classList.add('in');
        } else if (!entry.isIntersecting || r < 0.12) {
          sec.classList.remove('in');
        }
        const vid = sec.querySelector('video.clip');
        if (vid) {
          if (entry.isIntersecting && r >= 0.45 && !REDUCED) {
            const p = vid.play();
            if (p && typeof p.catch === 'function') p.catch(() => {});
          } else if (!entry.isIntersecting || r < 0.2 || REDUCED) {
            vid.pause();
          }
        }
      }
    }, { threshold: [0, 0.12, 0.2, 0.45, 0.7] });
    return io;
  }

  /* ── 라이트박스 ───────────────────────── */
  function openLightbox(item, sec) {
    const lb = $('#lightbox');
    const img = $('#lb-img');
    const vid = $('#lb-video');
    const cap = $('#lb-cap');
    if (!lb || !img) return;
    const isVideo = item.kind === 'video';
    if (isVideo) {
      img.hidden = true;
      img.removeAttribute('src');
      img.alt = '';
      if (vid) {
        vid.hidden = false;
        vid.poster = item.poster || '';
        vid.src = item.src;
        const p = vid.play();
        if (p && typeof p.catch === 'function') p.catch(() => {});
      }
      const inline = sec ? sec.querySelector('video.clip') : null;
      if (inline) inline.pause();
      lbVideoSec = sec || null;
    } else {
      if (vid) {
        vid.pause();
        vid.hidden = true;
        vid.removeAttribute('src');
      }
      img.hidden = false;
      img.src = item.src;
      img.alt = item.title || '';
      lbVideoSec = null;
    }
    if (cap) cap.textContent = [item.title, item.credit, item.medium].filter(Boolean).join('  ·  ');
    lastFocus = document.activeElement;
    lb.hidden = false;
    document.body.classList.add('lb-open');
    const close = $('#lb-close');
    if (close) close.focus();
  }

  function closeLightbox() {
    const lb = $('#lightbox');
    if (!lb || lb.hidden) return;
    lb.hidden = true;
    document.body.classList.remove('lb-open');
    const img = $('#lb-img');
    if (img) img.removeAttribute('src');
    const vid = $('#lb-video');
    if (vid) {
      vid.pause();
      vid.hidden = true;
      vid.removeAttribute('src');
    }
    if (lbVideoSec) {
      const inline = lbVideoSec.querySelector('video.clip');
      if (inline && !REDUCED) {
        const rect = lbVideoSec.getBoundingClientRect();
        const vh = window.innerHeight || 1;
        if (rect.top < vh && rect.bottom > 0) {
          const p = inline.play();
          if (p && typeof p.catch === 'function') p.catch(() => {});
        }
      }
      lbVideoSec = null;
    }
    if (lastFocus && typeof lastFocus.focus === 'function') lastFocus.focus();
    lastFocus = null;
  }

  /* ── 렌더 ─────────────────────────────── */
  function visibleIds() {
    if (state.view === 'saved') return state.order.filter((id) => state.saved.has(id));
    return state.order.slice();
  }

  function renumber() {
    const scenes = [...document.querySelectorAll('#stream .scene')];
    const total = scenes.length;
    scenes.forEach((sec, i) => {
      const cur = sec.querySelector('.idx .cur');
      const tot = sec.querySelector('.idx .tot');
      if (cur) cur.textContent = pad2(i + 1);
      if (tot) tot.textContent = pad2(total);
    });
  }

  function render({ keepScroll = false } = {}) {
    const stream = $('#stream');
    const adEnd = $('#ad-end');
    if (io) io.disconnect();
    stream.innerHTML = '';
    if (adEnd) adEnd.innerHTML = '';

    const ids = visibleIds();
    const n = ids.length;
    const inFeed = n > 0 ? Math.max(0, Math.floor((n - 1) / AD_EVERY)) : 0;
    const totalAds = inFeed + 1;

    if (adEnd) adEnd.appendChild(buildAdSlot(totalAds, totalAds));

    if (n === 0 && state.view === 'saved') {
      stream.innerHTML = `
        <div class="empty">
          <p>아직 저장한 장면이 없어요</p>
          <small>any scene, press ♡</small>
        </div>`;
      updateBar();
      if (!keepScroll) window.scrollTo({ top: 0, behavior: 'auto' });
      return;
    }

    const frag = document.createDocumentFragment();
    let adNo = 0;
    ids.forEach((id, i) => {
      const item = state.map.get(id);
      if (!item) return;
      frag.appendChild(buildScene(item, i + 1, n));
      if ((i + 1) % AD_EVERY === 0 && i + 1 < n) {
        adNo += 1;
        frag.appendChild(buildAdSlot(adNo, totalAds));
      }
    });
    stream.appendChild(frag);

    const observer = ensureObserver();
    stream.querySelectorAll('.scene').forEach((sec) => {
      wireScene(sec);
      observer.observe(sec);
    });

    updateBar();
    if (!keepScroll) window.scrollTo({ top: 0, behavior: 'auto' });
  }

  function updateBar() {
    const count = state.saved.size;
    const cntEl = $('#saved-count');
    if (cntEl) cntEl.textContent = count > 0 ? String(count) : '';
    const btn = $('#btn-saved');
    const ico = $('#saved-ico');
    if (btn) {
      const on = state.view === 'saved';
      btn.classList.toggle('on', on);
      btn.setAttribute('aria-pressed', String(on));
    }
    if (ico) ico.textContent = state.view === 'saved' ? '♥' : '♡';
  }

  /* ── 저장 ♡ ───────────────────────────── */
  function toggleSaved(id, btn, sec) {
    const nowSaved = !state.saved.has(id);
    if (nowSaved) state.saved.add(id);
    else state.saved.delete(id);
    writeSaved();

    if (btn) {
      btn.setAttribute('aria-pressed', String(nowSaved));
      btn.textContent = nowSaved ? '♥' : '♡';
    }
    updateBar();

    if (!nowSaved && state.view === 'saved' && sec) {
      sec.classList.add('out');
      const remove = () => {
        sec.remove();
        if (document.querySelectorAll('#stream .scene').length === 0) render({ keepScroll: true });
        else renumber();
      };
      if (REDUCED) remove();
      else setTimeout(remove, 420);
    }
  }

  /* ── 셔플 ─────────────────────────────── */
  function shuffle() {
    const arr = state.order.slice();
    for (let i = arr.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [arr[i], arr[j]] = [arr[j], arr[i]];
    }
    if (arr.length > 2 && arr.every((v, i) => v === state.order[i])) {
      [arr[0], arr[1]] = [arr[1], arr[0]];
      [arr[arr.length - 1], arr[arr.length - 2]] = [arr[arr.length - 2], arr[arr.length - 1]];
    }
    state.order = arr;
    if (state.view === 'saved' && state.saved.size === 0) {
      updateBar();
      return;
    }
    render();
  }

  /* ── 이벤트 연결 ──────────────────────── */
  function bind() {
    const stream = $('#stream');

    stream.addEventListener('click', (e) => {
      const chip = e.target.closest('.chip');
      if (chip) {
        copyHex(chip.dataset.hex || '', chip);
        return;
      }
      const like = e.target.closest('.like');
      if (like) {
        const sec = like.closest('.scene');
        if (sec) toggleSaved(sec.dataset.id, like, sec);
        return;
      }
      const frame = e.target.closest('.frame');
      if (frame) {
        const sec = frame.closest('.scene');
        const item = sec ? state.map.get(sec.dataset.id) : null;
        if (item) openLightbox(item, sec);
      }
    });

    $('#btn-shuffle').addEventListener('click', shuffle);
    const again = $('#btn-shuffle-2');
    if (again) again.addEventListener('click', shuffle);

    $('#btn-saved').addEventListener('click', () => {
      state.view = state.view === 'saved' ? 'all' : 'saved';
      render();
    });

    $('#btn-theme').addEventListener('click', () => {
      const cur = document.documentElement.dataset.theme === 'dark' ? 'dark' : 'light';
      applyTheme(cur === 'light' ? 'dark' : 'light');
    });

    const lb = $('#lightbox');
    const lbClose = $('#lb-close');
    if (lbClose) lbClose.addEventListener('click', closeLightbox);
    if (lb) lb.addEventListener('click', (e) => { if (e.target === lb) closeLightbox(); });

    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape') {
        if (lb && !lb.hidden) { closeLightbox(); return; }
        if (state.view === 'saved') { state.view = 'all'; render(); }
      }
    });
  }

  /* ── 시작 ─────────────────────────────── */
  async function main() {
    const stored = (() => { try { return localStorage.getItem(LS_THEME); } catch (_) { return null; } })();
    applyTheme(stored || 'light');
    bind();

    let feed;
    try {
      const res = await fetch('feed.json', { cache: 'no-cache' });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      feed = await res.json();
    } catch (err) {
      $('#stream').innerHTML = '<div class="empty"><p>feed.json 을 읽지 못했어요</p></div>';
      return;
    }

    const items = Array.isArray(feed.items) ? feed.items : [];
    state.map = new Map(items.map((it) => [it.id, it]));
    const baseOrder = items.map((it) => it.id);
    const order = Array.isArray(feed.order) && feed.order.length ? feed.order : baseOrder;
    state.order = order.filter((id) => state.map.has(id));
    baseOrder.forEach((id) => { if (!state.order.includes(id)) state.order.push(id); });

    render();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', main);
  else main();
})();
