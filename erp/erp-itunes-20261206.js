/* ============================================================================
   미르스타푸드 ERP /erp/ · 아이튠즈 실버 UI 보조 스크립트 (2026-12-06)
   ----------------------------------------------------------------------------
   겉모습만 담당한다. 저장·계산·조회 규칙은 건드리지 않는다.
     · 상단 전광판(오늘 입고·출고·알림)을 기존 조회 함수 결과로 갱신
     · 상단 통합 검색 → 지금 화면의 검색칸으로 넘김(Enter)
     · 상단 빠른 등록(입고·출고·이동) → 기존 openEditor 로 연결
   ========================================================================== */
(() => {
  'use strict';

  const $ = id => document.getElementById(id);

  /* ---------------------------------------------------------- 전광판 */
  const readCount = (pageName, day) => {
    try {
      const list = (typeof rows === 'function') ? rows(pageName) : [];
      return list.filter(r => r && r['날짜'] === day).length;
    } catch (e) { return null; }
  };
  const readAlerts = () => {
    try {
      if (typeof expirySummary === 'function') return expirySummary().alerts.length;
    } catch (e) { /* 조회 함수가 없거나 데이터가 비어 있으면 0 */ }
    return null;
  };
  const paint = () => {
    const box = $('itLcd');
    if (!box) return;
    let day = '';
    try { day = (typeof today === 'function') ? today() : ''; } catch (e) { day = ''; }
    const inN = readCount('입고입력', day);
    const outN = readCount('출고입력', day);
    const alertN = readAlerts();
    const set = (id, v) => {
      const el = $(id);
      if (!el) return;
      const text = v === null ? '–' : String(v);
      if (el.textContent !== text) el.textContent = text;
    };
    set('itIn', inN);
    set('itOut', outN);
    set('itAlert', alertN);
    const led = box.querySelector('.it-led');
    if (led) led.classList.toggle('off', !(inN || outN || alertN));
  };

  /* 화면이 다시 그려질 때마다 전광판도 같이 맞춘다 */
  try {
    if (typeof render === 'function') {
      const original = render;
      window.render = function () {
        const out = original.apply(this, arguments);
        paint();
        return out;
      };
    }
  } catch (e) { /* 함수를 감쌀 수 없으면 주기 갱신만 쓴다 */ }

  /* ------------------------------------------------------- 통합 검색 */
  const pageSearch = () => {
    const main = $('main');
    if (!main) return null;
    return main.querySelector('.searchbox input') || main.querySelector('input[type="search"]') || null;
  };
  const runSearch = () => {
    const box = $('itSearch');
    if (!box) return;
    const value = box.value.trim();
    const target = pageSearch();
    if (!target) {
      /* 검색칸이 없는 화면이면 재고현황으로 옮긴 뒤 다시 시도한다 */
      try { if (typeof go === 'function') go('재고현황'); } catch (e) { return; }
      setTimeout(() => {
        const next = pageSearch();
        if (!next) return;
        next.value = value;
        next.dispatchEvent(new Event('input', { bubbles: true }));
      }, 140);
      return;
    }
    target.value = value;
    target.dispatchEvent(new Event('input', { bubbles: true }));
  };

  /* ------------------------------------------------------- 빠른 등록 */
  document.querySelectorAll('[data-it-new]').forEach(button => {
    button.addEventListener('click', event => {
      event.preventDefault();
      const page = button.dataset.itNew;
      try {
        if (typeof txLeave === 'function' && !txLeave()) return;
        if (typeof openEditor === 'function') openEditor(page);
      } catch (e) { /* 기존 화면 가드가 막는 경우는 그대로 둔다 */ }
    });
  });

  /* ------------------------------------------------------------ 시작 */
  const start = () => {
    paint();
    setInterval(paint, 5000);
    const box = $('itSearch');
    if (!box) return;
    box.addEventListener('keydown', event => {
      if (event.key === 'Enter') { event.preventDefault(); runSearch(); }
      if (event.key === 'Escape') { box.value = ''; box.blur(); }
    });
    document.addEventListener('keydown', event => {
      if ((event.ctrlKey || event.metaKey) && (event.key === 'k' || event.key === 'K')) {
        event.preventDefault();
        box.focus();
        box.select();
      }
    });
  };

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start);
  else start();
})();
