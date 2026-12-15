// Shared interactive UI behaviors for the Mohede portal
// Handles: mobile nav drawer, accessible tabs, copy buttons, docs search, Try-in-Playground links

import { encodeShareCode } from './mohede-engine.js';

function initNavDrawer() {
  const toggle = document.querySelector('[data-nav-toggle]');
  const drawer = document.querySelector('[data-nav-drawer]');
  if (!toggle || !drawer) return;

  const setOpen = (open) => {
    drawer.classList.toggle('is-open', open);
    toggle.setAttribute('aria-expanded', String(open));
    toggle.textContent = open ? '✕' : '☰';
  };

  toggle.addEventListener('click', () => {
    const isOpen = drawer.classList.contains('is-open');
    setOpen(!isOpen);
  });

  drawer.querySelectorAll('a').forEach((link) => {
    link.addEventListener('click', () => setOpen(false));
  });

  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && drawer.classList.contains('is-open')) {
      setOpen(false);
      toggle.focus();
    }
  });
}

function initTabs() {
  document.querySelectorAll('[data-tabs]').forEach((root) => {
    const tabs = [...root.querySelectorAll('[role="tab"]')];
    const panels = [...root.querySelectorAll('[role="tabpanel"]')];
    if (!tabs.length) return;

    const activate = (tab) => {
      const targetId = tab.getAttribute('aria-controls');
      tabs.forEach((t) => {
        const active = t === tab;
        t.setAttribute('aria-selected', String(active));
        t.tabIndex = active ? 0 : -1;
      });
      panels.forEach((p) => {
        p.hidden = p.id !== targetId;
      });
    };

    tabs.forEach((tab, idx) => {
      tab.addEventListener('click', () => activate(tab));
      tab.addEventListener('keydown', (e) => {
        if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') {
          e.preventDefault();
          const next = e.key === 'ArrowRight'
            ? tabs[(idx + 1) % tabs.length]
            : tabs[(idx - 1 + tabs.length) % tabs.length];
          activate(next);
          next.focus();
        }
      });
    });
  });
}

async function copyText(text) {
  if (navigator.clipboard?.writeText) {
    await navigator.clipboard.writeText(text);
    return;
  }
  const ta = document.createElement('textarea');
  ta.value = text;
  ta.style.position = 'fixed';
  ta.style.opacity = '0';
  document.body.appendChild(ta);
  ta.select();
  document.execCommand('copy');
  ta.remove();
}

function initCopyButtons() {
  document.querySelectorAll('[data-copy-btn]').forEach((btn) => {
    btn.addEventListener('click', async () => {
      const targetId = btn.getAttribute('data-copy-target');
      const rawText = btn.getAttribute('data-copy-text');
      let text = rawText;
      if (!text && targetId) {
        text = document.getElementById(targetId)?.textContent ?? '';
      }
      if (!text) {
        const block = btn.closest('.code-block, .code-card');
        text = block?.querySelector('pre')?.textContent ?? '';
      }
      if (!text) return;
      const orig = btn.textContent;
      try {
        await copyText(text.trim());
        btn.textContent = 'Tersalin ✓';
        setTimeout(() => { btn.textContent = orig; }, 1800);
      } catch {
        btn.textContent = 'Gagal salin';
        setTimeout(() => { btn.textContent = orig; }, 1800);
      }
    });
  });
}

function initTryLinks() {
  document.querySelectorAll('[data-try-playground]').forEach((link) => {
    const code = link.getAttribute('data-try-code')
      || link.closest('.code-block, .code-card')?.querySelector('pre')?.textContent
      || '';
    if (!code.trim()) return;
    const encoded = encodeShareCode(code.trim());
    link.setAttribute('href', `/playground#kode=${encoded}`);
  });
}

function initDocSearch() {
  const input = document.querySelector('[data-doc-search]');
  if (!input) return;
  const statusEl = document.querySelector('[data-doc-search-status]');
  const emptyEl = document.querySelector('[data-doc-empty]');
  const sections = [...document.querySelectorAll('[data-searchable]')];
  const diagRows = [...document.querySelectorAll('[data-diag-row]')];

  const applyFilter = () => {
    const q = input.value.trim().toLowerCase();
    if (!q) {
      sections.forEach((s) => { s.hidden = false; });
      diagRows.forEach((r) => { r.hidden = false; });
      if (emptyEl) emptyEl.hidden = true;
      if (statusEl) statusEl.textContent = `Menampilkan semua ${sections.length} bagian dokumentasi.`;
      return;
    }

    let visibleSections = 0;
    let visibleDiag = 0;

    diagRows.forEach((row) => {
      const match = row.textContent.toLowerCase().includes(q);
      row.hidden = !match;
      if (match) visibleDiag++;
    });

    sections.forEach((sec) => {
      const isDiagSec = sec.id === 'diagnostik';
      const match = isDiagSec
        ? visibleDiag > 0 || sec.querySelector('h2')?.textContent.toLowerCase().includes(q)
        : sec.textContent.toLowerCase().includes(q);
      sec.hidden = !match;
      if (match) visibleSections++;
    });

    if (emptyEl) emptyEl.hidden = visibleSections > 0;
    if (statusEl) {
      statusEl.textContent = visibleSections > 0
        ? `Ditemukan ${visibleSections} bagian cocok untuk "${input.value.trim()}".`
        : `Tidak ada hasil untuk "${input.value.trim()}".`;
    }
  };

  input.addEventListener('input', applyFilter);
  applyFilter();
}

export function initSiteUI() {
  if (typeof document === 'undefined') return;
  initNavDrawer();
  initTabs();
  initCopyButtons();
  initTryLinks();
  initDocSearch();
}

if (typeof document !== 'undefined') {
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initSiteUI);
  } else {
    initSiteUI();
  }
}
