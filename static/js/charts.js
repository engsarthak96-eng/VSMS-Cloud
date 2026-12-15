/* VSMS lightweight chart engine — pure SVG, zero dependencies, theme-aware.
   Usage: <div class="chart" data-chart="bar|line|donut|hbar" data-points='[["Jan",10],["Feb",20]]' data-prefix="₹"></div> */
(function () {
  'use strict';
  var NS = 'http://www.w3.org/2000/svg';

  function css(name, fallback) {
    var v = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
    return v || fallback;
  }
  function palette() {
    return [css('--accent', '#b8923a'), css('--blue', '#2f63d0'), css('--green', '#12936a'), css('--purple', '#7554d4'), css('--orange', '#c9800c'), css('--red', '#d2434f'), css('--accent-2', '#e2c27c')];
  }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function fmt(n, o) {
    n = Number(n) || 0;
    var s = Math.abs(n) >= 1000 ? n.toLocaleString('en-IN', { maximumFractionDigits: 0 }) : (Math.round(n * 100) / 100).toString();
    return (o.prefix || '') + s + (o.suffix || '');
  }
  function short(n) {
    n = Number(n) || 0;
    if (n >= 10000000) return (n / 10000000).toFixed(1).replace(/\.0$/, '') + 'Cr';
    if (n >= 100000) return (n / 100000).toFixed(1).replace(/\.0$/, '') + 'L';
    if (n >= 1000) return (n / 1000).toFixed(1).replace(/\.0$/, '') + 'k';
    return String(Math.round(n * 10) / 10);
  }
  function niceMax(v) {
    if (v <= 0) return 1;
    var p = Math.pow(10, Math.floor(Math.log10(v))), f = v / p;
    var n = f <= 1 ? 1 : f <= 2 ? 2 : f <= 5 ? 5 : 10;
    return n * p;
  }
  function tipFor(el) {
    var t = el.querySelector('.chart-tip');
    if (!t) { t = document.createElement('div'); t.className = 'chart-tip'; el.appendChild(t); }
    return t;
  }
  function bindTips(el, sel, textFn) {
    var tip = tipFor(el);
    el.querySelectorAll(sel).forEach(function (node, i) {
      function show() {
        var r = node.getBoundingClientRect(), b = el.getBoundingClientRect();
        tip.textContent = textFn(i);
        tip.style.left = (r.left - b.left + r.width / 2) + 'px';
        tip.style.top = (r.top - b.top) + 'px';
        tip.style.opacity = 1;
      }
      node.addEventListener('mouseenter', show);
      node.addEventListener('focus', show);
      node.addEventListener('touchstart', show, { passive: true });
      node.addEventListener('mouseleave', function () { tip.style.opacity = 0; });
      node.addEventListener('blur', function () { tip.style.opacity = 0; });
    });
  }

  function bar(el, pts, o) {
    var W = 640, H = 280, m = { t: 14, r: 10, b: 34, l: 46 };
    var max = niceMax(Math.max.apply(null, pts.map(function (p) { return p[1]; })));
    var iw = W - m.l - m.r, ih = H - m.t - m.b, n = pts.length, bw = Math.min(54, iw / n * 0.56), step = iw / n;
    var acc = css('--accent', '#b8923a'), acc2 = css('--accent-2', '#e2c27c');
    var id = 'g' + Math.random().toString(36).slice(2, 7);
    var s = '<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + esc(o.label || 'Bar chart') + '"><defs><linearGradient id="' + id + '" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="' + acc2 + '"/><stop offset="1" stop-color="' + acc + '"/></linearGradient></defs>';
    for (var g = 0; g <= 4; g++) {
      var y = m.t + ih - ih * g / 4;
      s += '<line class="grid-line" x1="' + m.l + '" x2="' + (W - m.r) + '" y1="' + y + '" y2="' + y + '"/><text class="axis-text" x="' + (m.l - 8) + '" y="' + (y + 4) + '" text-anchor="end">' + short(max * g / 4) + '</text>';
    }
    pts.forEach(function (p, i) {
      var h = Math.max(2, ih * p[1] / max), x = m.l + step * i + (step - bw) / 2, y2 = m.t + ih - h;
      s += '<rect class="bar" tabindex="0" style="animation-delay:' + (i * 70) + 'ms" x="' + x + '" y="' + y2 + '" width="' + bw + '" height="' + h + '" rx="7" fill="url(#' + id + ')"/>';
      var lab = String(p[0]); if (lab.length > 9 && n > 6) lab = lab.slice(0, 8) + '…';
      s += '<text class="axis-text" x="' + (x + bw / 2) + '" y="' + (H - 12) + '" text-anchor="middle">' + esc(lab) + '</text>';
    });
    el.innerHTML = s + '</svg>';
    bindTips(el, '.bar', function (i) { return pts[i][0] + ' · ' + fmt(pts[i][1], o); });
  }

  function line(el, pts, o) {
    var W = 640, H = 280, m = { t: 16, r: 18, b: 34, l: 46 };
    var max = niceMax(Math.max.apply(null, pts.map(function (p) { return p[1]; })));
    var iw = W - m.l - m.r, ih = H - m.t - m.b, n = pts.length;
    var acc = css('--accent', '#b8923a'), acc2 = css('--accent-2', '#e2c27c');
    var id = 'a' + Math.random().toString(36).slice(2, 7);
    function X(i) { return n === 1 ? m.l + iw / 2 : m.l + iw * i / (n - 1); }
    function Y(v) { return m.t + ih - ih * v / max; }
    var d = pts.map(function (p, i) { return (i ? 'L' : 'M') + X(i).toFixed(1) + ' ' + Y(p[1]).toFixed(1); }).join(' ');
    var area = d + ' L' + X(n - 1) + ' ' + (m.t + ih) + ' L' + X(0) + ' ' + (m.t + ih) + ' Z';
    var s = '<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + esc(o.label || 'Line chart') + '"><defs><linearGradient id="' + id + '" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="' + acc2 + '" stop-opacity=".45"/><stop offset="1" stop-color="' + acc + '" stop-opacity="0"/></linearGradient></defs>';
    for (var g = 0; g <= 4; g++) {
      var y = m.t + ih - ih * g / 4;
      s += '<line class="grid-line" x1="' + m.l + '" x2="' + (W - m.r) + '" y1="' + y + '" y2="' + y + '"/><text class="axis-text" x="' + (m.l - 8) + '" y="' + (y + 4) + '" text-anchor="end">' + short(max * g / 4) + '</text>';
    }
    s += '<path class="area-path" d="' + area + '" fill="url(#' + id + ')"/><path class="line-path" d="' + d + '"/>';
    var every = Math.ceil(n / 8);
    pts.forEach(function (p, i) {
      s += '<circle class="dot-pt" tabindex="0" cx="' + X(i) + '" cy="' + Y(p[1]) + '" r="4.5"/>';
      if (i % every === 0 || i === n - 1) s += '<text class="axis-text" x="' + X(i) + '" y="' + (H - 12) + '" text-anchor="middle">' + esc(String(p[0]).slice(-5)) + '</text>';
    });
    el.innerHTML = s + '</svg>';
    var path = el.querySelector('.line-path');
    if (path && path.getTotalLength) path.style.setProperty('--len', Math.ceil(path.getTotalLength()) + 2);
    bindTips(el, '.dot-pt', function (i) { return pts[i][0] + ' · ' + fmt(pts[i][1], o); });
  }

  function donut(el, pts, o) {
    var total = pts.reduce(function (a, p) { return a + (Number(p[1]) || 0); }, 0);
    var pal = palette(), R = 78, C = 2 * Math.PI * R, off = 0, S = 200;
    var s = '<svg viewBox="0 0 ' + S + ' ' + S + '" style="width:210px;max-width:100%" role="img" aria-label="' + esc(o.label || 'Donut chart') + '"><g transform="rotate(-90 100 100)"><circle cx="100" cy="100" r="' + R + '" fill="none" stroke="' + css('--surface-3', '#eee') + '" stroke-width="26"/>';
    pts.forEach(function (p, i) {
      var len = total ? C * (Number(p[1]) || 0) / total : 0;
      s += '<circle class="seg" tabindex="0" cx="100" cy="100" r="' + R + '" fill="none" stroke="' + pal[i % pal.length] + '" stroke-width="26" stroke-dasharray="' + Math.max(0, len - 3) + ' ' + (C - Math.max(0, len - 3)) + '" stroke-dashoffset="' + (-off) + '" style="transition:stroke-dasharray 1s cubic-bezier(.22,.8,.3,1)"/>';
      off += len;
    });
    s += '</g><text class="donut-center" x="100" y="106" text-anchor="middle">' + short(total) + '</text><text class="donut-sub" x="100" y="126" text-anchor="middle">' + esc(o.center || 'TOTAL') + '</text></svg>';
    var legend = '<div class="legend">' + pts.map(function (p, i) { return '<div class="legend-item"><i style="background:' + pal[i % pal.length] + '"></i><span>' + esc(p[0]) + '</span><b>' + fmt(p[1], o) + '</b></div>'; }).join('') + '</div>';
    el.innerHTML = '<div class="donut-wrap">' + s + legend + '</div>';
    bindTips(el, '.seg', function (i) { return pts[i][0] + ' · ' + fmt(pts[i][1], o) + (total ? ' (' + Math.round(100 * pts[i][1] / total) + '%)' : ''); });
  }

  function hbar(el, pts, o) {
    var max = Math.max.apply(null, pts.map(function (p) { return p[1]; })) || 1;
    el.innerHTML = '<div class="hbar">' + pts.map(function (p, i) {
      return '<div class="hbar-row"><span>' + esc(p[0]) + '</span><div class="hbar-track"><span class="hbar-fill" style="width:' + Math.max(3, 100 * p[1] / max) + '%;animation-delay:' + (i * 80) + 'ms"></span></div><b>' + fmt(p[1], o) + '</b></div>';
    }).join('') + '</div>';
  }

  var kinds = { bar: bar, line: line, donut: donut, hbar: hbar };

  function render(el) {
    var pts;
    try { pts = JSON.parse(el.getAttribute('data-points') || '[]'); } catch (e) { pts = []; }
    pts = pts.filter(function (p) { return p && p.length >= 2; }).map(function (p) { return [p[0], Number(p[1]) || 0]; });
    var o = { prefix: el.getAttribute('data-prefix') || '', suffix: el.getAttribute('data-suffix') || '', center: el.getAttribute('data-center') || '', label: el.getAttribute('data-label') || '' };
    if (!pts.length) { el.innerHTML = '<div class="empty">' + (el.getAttribute('data-empty') || 'No data yet — it will appear here automatically.') + '</div>'; return; }
    (kinds[el.getAttribute('data-chart')] || bar)(el, pts, o);
  }
  function renderAll() { document.querySelectorAll('[data-chart]').forEach(render); }

  window.VCharts = { render: render, renderAll: renderAll };
  document.addEventListener('DOMContentLoaded', renderAll);
  document.addEventListener('vsms:themechange', renderAll);
})();
