(() => {
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)], root = document.body.dataset.up;
  const el = (t, a = {}, ...k) => { const e = document.createElement(t); for (const [n, v] of Object.entries(a)) n === "text" ? e.textContent = v : e.setAttribute(n, v); e.append(...k); return e; };
  const plain = s => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  const get = f => fetch(root + "data/" + f).then(r => { if (!r.ok) throw Error(r.status); return r.json(); });
  const cap = s => s[0].toUpperCase() + s.slice(1);
  const tag = l => { const s = el("span", { class: "tag" }); s.innerHTML = `<svg class="i" viewBox="0 0 20 20" width="20" height="20" aria-hidden="true"><use href="#i-${l.replaceAll(" ", "-")}"/></svg>`; s.append(cap(l)); return s; };

  // open the promise named in the address
  const open = () => { const d = location.hash.length > 1 && document.getElementById(decodeURIComponent(location.hash.slice(1))); if (d && d.matches("details")) { d.closest(".tp").hidden = d.hidden = false; d.open = true; d.scrollIntoView(); } };
  addEventListener("hashchange", open); open();

  // company page filters
  const f = $(".filt");
  if (f) {
    const on = { t: "", l: "" }; f.hidden = false;
    f.addEventListener("click", e => { const b = e.target.closest("button"); if (!b) return; on[b.dataset.k] = b.dataset.v; $$("button", b.parentNode).forEach(x => x.setAttribute("aria-pressed", x === b));
      let n = 0; $$(".goal").forEach(g => { g.hidden = !((!on.t || g.dataset.t.split(" ").includes(on.t)) && (!on.l || g.dataset.l === on.l)); n += !g.hidden; });
      $$(".tp").forEach(s => s.hidden = !$(".goal:not([hidden])", s));
      $("p", f).textContent = `${n} promises shown`; let z = $("#none"); if (!z) { z = el("p", { id: "none", text: "No promise matches both choices. Pick “All topics” or “All labels” to see more." }); f.after(z); } z.hidden = n > 0;
      const s = new URLSearchParams(); if (on.t) s.set("topic", on.t); if (on.l) s.set("label", on.l); history.replaceState(null, "", location.pathname + (String(s) && "?" + s) + (e.isTrusted ? "" : location.hash)); });
    const at = new URLSearchParams(location.search); for (const [k, v] of [["t", at.get("topic")], ["l", at.get("label")]]) if (v) $$("button", f).find(b => b.dataset.k === k && b.dataset.v === v)?.click(); if (location.hash) open();
  }

  // the bar at the top steps aside while reading down and returns on the way up
  const top = $(".top"); let y0 = scrollY; addEventListener("scroll", () => { const y = scrollY; if (Math.abs(y - y0) < 6) return; top.classList.toggle("away", y > y0 && y > 160 && !top.contains(document.activeElement)); top.classList.toggle("over", y > 8); y0 = y; }, { passive: true });
  top.addEventListener("focusin", () => top.classList.remove("away"));

  // headings roll in once, when they are first reached
  const up = $$(".up"); if (!matchMedia("(prefers-reduced-motion:reduce)").matches) up.forEach(x => x.classList.add("wait")); const seen = new IntersectionObserver(l => l.forEach(x => { if (x.isIntersecting) { x.target.classList.remove("wait"); seen.unobserve(x.target); } }), { rootMargin: "0px 0px -12% 0px" }); up.forEach(x => seen.observe(x));

  // the companies turn around the headline, one ring for each sector. The full list with links is further down the page.
  const orb = $(".orbit");
  if (orb) Promise.all([get("orbit.json"), new Promise(ok => { const i = new Image(); i.onload = () => ok(i); i.onerror = () => ok(null); i.src = "logos.webp"; }), document.fonts.load("650 20px Public Sans")]).then(([d, img]) => {
    const cv = $("canvas", orb), cx = cv.getContext("2d"), mid = $(".mid", orb), tip = $(".tip", orb), btn = $("#spin"), css = getComputedStyle(document.body), v = n => css.getPropertyValue("--" + n).trim();
    const ink = v("ink"), line = v("line"), cols = ["plastic", "packaging", "waste", "water", "nature"].map(v), still = matchMedia("(prefers-reduced-motion:reduce)").matches, keys = Object.keys(d.sectors);
    const rings = keys.map((k, i) => ({ a: i * Math.PI / 20, c: d.c.filter(c => c[2] === k) }));
    const all = rings.flatMap((r, i) => r.c.map((c, j) => ({ r: i, off: j / r.c.length * Math.PI * 2, id: c[0], n: c[1], t: c[3], sum: c[3].reduce((a, b) => a + b, 0), l: img && c[4] })));
    let W, H, X, Y, R, T, S, step, spin = 0, box, keep = [], go = !still, seen = true, raf = 0, last = 0, born = still ? -1e9 : performance.now(), push = 0, hot = null, drag = null, moved = 0;
    const size = () => { const o = orb.getBoundingClientRect(), m = mid.getBoundingClientRect(), s = Math.min(devicePixelRatio || 1, 2); W = o.width; H = cv.clientHeight; cv.width = W * s; cv.height = H * s; cx.setTransform(s, 0, 0, s, 0, 0); box = $("h1", mid).getBoundingClientRect(); box = [m.left - o.left + (m.width - Math.min(m.width, 640)) / 2, m.top - o.top + 8, Math.min(m.width, 640), m.height - 8]; keep = [box, ...$$(".under>*", orb).map(x => { const b = x.getBoundingClientRect(); return [b.left - o.left, b.top - o.top, b.width, b.height]; })]; X = W / 2; Y = m.top - o.top + m.height / 2;
      const phone = W < 736; S = phone ? .72 : Math.min(1, .8 + W / 7200); const hole = m.height / 2 + (phone ? 34 : 42); R = phone ? hole * 1.35 : Math.max(m.width / 2 + 70, hole * 1.9); T = hole / R / .84; step = phone ? .17 : .155;
      for (const p of all) { if (p.l) { p.w = p.l[2] * .38; p.h = p.l[3] * .38; } else { cx.font = "650 17px Public Sans"; p.t2 = [p.n]; const wd = p.n.split(" "); if (cx.measureText(p.n).width > 122 && wd.length > 1) { let k = 1, best = 1e9; for (let i = 1; i < wd.length; i++) { const m = Math.max(...[wd.slice(0, i), wd.slice(i)].map(x => cx.measureText(x.join(" ")).width)); if (m < best) { best = m; k = i; } } p.t2 = [wd.slice(0, k).join(" "), wd.slice(k).join(" ")]; } p.w = Math.max(...p.t2.map(x => cx.measureText(x).width)); p.h = p.t2.length * 18; } } };
    const draw = t => { const age = Math.min(1, (t - born) / 1900), e = 1 - (1 - age) ** 4, gone = Math.min(1, Math.max(0, scrollY / (H * .9))), open = 1 + (1 - e) * .9 + gone * 1.1, tilt = Math.min(1, T + (1 - e) * .3 + gone * .35);
      cx.clearRect(0, 0, W, H); const fade = Math.min(1, age * 2.2) * (1 - gone);
      cx.strokeStyle = line; cx.lineWidth = 1; cx.globalAlpha = fade; rings.forEach((_, i) => { const r = R * (1 + i * step) * open; cx.beginPath(); for (let k = 0; k <= 72; k++) { const a = k / 72 * Math.PI * 2, z = Math.cos(a), s = 1 / (1 - .2 * z); cx.lineTo(X + Math.sin(a) * r * s, Y + z * r * tilt * s); } cx.stroke(); });
      for (const p of all) { const g = rings[p.r], a = spin + g.a + p.off + p.r * ((1 - e) * .7 + gone * .35), z = Math.cos(a), s = 1 / (1 - .2 * z), r = R * (1 + p.r * step) * open; p.z = z; p.s = s * S; p.x = X + Math.sin(a) * r * s; p.y = Y + z * r * tilt * s; }
      all.sort((a, b) => a.z - b.z);
      for (let me = 0; me < all.length; me++) { const p = all[me], w = p.w * p.s, h = p.h * p.s; p.on = p.x + w > 0 && p.x - w < W && p.y + h > 0 && p.y - h < H; if (!p.on) continue; const k = (p.z + 1) / 2, near = Math.min(...keep.map(b => Math.max(b[0] - p.x - w / 2, p.x - w / 2 - b[0] - b[2], b[1] - p.y - h / 2 - 8, p.y - h / 2 - b[1] - b[3]))), front = all.slice(me + 1).reduce((m, q) => Math.min(m, Math.max(Math.abs(q.x - p.x) - (q.w * q.s + w) / 2, Math.abs(q.y - p.y) - (q.h * q.s + h) / 2 - 8)), 99), clear = Math.min(1, Math.max(0, near / 22)) * Math.min(1, Math.max(0, front / 12 + .5)); if (!clear) { p.on = false; continue; }
        cx.globalAlpha = clear; cx.globalCompositeOperation = "destination-out"; cx.fillStyle = "#000"; cx.beginPath(); cx.roundRect(p.x - w / 2 - 5, p.y - h / 2 - 4, w + 10, h + 13, 6); cx.fill(); cx.globalCompositeOperation = "source-over";
        cx.globalAlpha = clear * fade * (hot ? (p === hot ? 1 : .22) : .3 + .7 * k ** 1.3);
        if (p.l) cx.drawImage(img, ...p.l, p.x - w / 2, p.y - h / 2, w, h); else { cx.font = `650 ${17 * p.s}px Public Sans`; cx.textAlign = "center"; cx.textBaseline = "middle"; cx.fillStyle = ink; p.t2.forEach((x, i) => cx.fillText(x, p.x, p.y + (i - (p.t2.length - 1) / 2) * 18 * p.s)); }
        if (p.sum) { const b = Math.max(10, Math.min(64, p.sum * .55)) * p.s; let q = p.x - b / 2; p.t.forEach((n, i) => { const u = b * n / p.sum; cx.fillStyle = cols[i]; cx.fillRect(q, p.y + h / 2 + 5 * p.s, u, 3 * p.s); q += u; }); } }
      cx.globalAlpha = 1; return age < 1; };
    const tick = t => { raf = 0; const dt = Math.min(.05, (t - last) / 1000 || 0); last = t; const kick = Math.max(0, 1 - (t - born) / 2400) ** 3 * 14, slow = hot && !drag ? .12 : 1;
      push *= .955 ** (dt * 60); if (Math.abs(push) < .002) push = 0; spin += ((go ? .055 * (1 + kick) : 0) * slow + (drag ? 0 : push)) * dt;
      const busy = draw(t); if (seen && (go || busy || push || drag)) raf = requestAnimationFrame(tick); };
    const wake = () => { if (!raf && seen) { last = performance.now(); raf = requestAnimationFrame(tick); } };
    const say = () => { btn.textContent = go ? "Pause" : "Play"; }; btn.hidden = $(".drag", orb).hidden = false; say(); btn.addEventListener("click", () => { go = !go; push = 0; say(); wake(); });
    const at = e => { const o = cv.getBoundingClientRect(), x = e.clientX - o.left, y = e.clientY - o.top; if (e.target.closest(".mid,.under")) return null; for (let i = all.length - 1; i >= 0; i--) { const p = all[i]; if (p.on && Math.abs(p.x - x) < p.w * p.s / 2 + 8 && Math.abs(p.y - y) < p.h * p.s / 2 + 10) return p; } return null; };
    const show = (p, e) => { if (p !== hot) { hot = p; wake(); } tip.hidden = !p; orb.style.cursor = drag ? "grabbing" : p ? "pointer" : ""; if (p) { tip.replaceChildren(el("b", { text: p.n }), `${d.sectors[keys[p.r]]}, ${p.sum ? p.sum + (p.sum === 1 ? " promise" : " promises") : "no promises to show"}`); place(tip, orb, e); } };
    orb.addEventListener("pointerdown", e => { if (e.button || e.target.closest(".find,.under,.tip")) return; drag = { x: e.clientX, t: e.timeStamp, id: e.pointerId }; moved = 0; push = 0; });
    addEventListener("pointermove", e => { if (!drag || e.pointerId !== drag.id) return; const dx = e.clientX - drag.x, a = dx / R; moved += Math.abs(dx); if (moved > 6) { getSelection().removeAllRanges(); spin += a; push = push * .6 + a / Math.max(.008, (e.timeStamp - drag.t) / 1000) * .4; show(null, e); wake(); } drag.x = e.clientX; drag.t = e.timeStamp; });
    const drop = e => { if (!drag || e.pointerId !== drag.id) return; if (e.timeStamp - drag.t > 90) push = 0; push = Math.max(-5, Math.min(5, push)); drag = null; orb.style.cursor = ""; wake(); }; addEventListener("pointerup", drop); addEventListener("pointercancel", drop);
    orb.addEventListener("pointermove", e => { if (e.pointerType === "mouse" && !drag) show(at(e), e); }); orb.addEventListener("pointerleave", e => { if (!drag) show(null, e); });
    orb.addEventListener("focusin", () => { hot = null; tip.hidden = true; wake(); });
    orb.addEventListener("click", e => { if (moved > 6) return; const p = at(e); if (p) location.href = `company/${p.id}.html`; });
    addEventListener("scroll", () => { if (seen) { if (hot) { hot = null; tip.hidden = true; } wake(); } }, { passive: true });
    new IntersectionObserver(l => { seen = l[0].isIntersecting; wake(); }).observe(orb); new ResizeObserver(() => { size(); wake(); draw(performance.now()); }).observe(orb); size(); wake();
  }).catch(() => orb.classList.add("bare"));

  // name the promise under the pointer
  const place = (tip, box, e) => { const r = box.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top, w = tip.offsetWidth; tip.style.transform = `translate(${Math.max(0, Math.min(x + 14, r.width - w))}px,${y + 18}px)`; };
  const mouse = matchMedia("(hover:hover)");
  for (const m of $$(".moves")) {
    const tip = $(".tip", m), seg = $(".seg", m);
    m.addEventListener("pointermove", e => { const g = e.target.closest(".mv"); tip.hidden = !g; if (!g) return; tip.replaceChildren(el("b", { text: g.dataset.n }), g.dataset.p, el("br"), g.dataset.y); place(tip, m, e); });
    m.addEventListener("pointerleave", () => tip.hidden = true);
    m.addEventListener("click", e => { const g = e.target.closest(".mv"); if (g && mouse.matches) location.href = g.dataset.u; });
    if (seg) { seg.hidden = false; seg.addEventListener("click", e => { const b = e.target.closest("button"); if (!b) return; $$("button", seg).forEach(x => x.setAttribute("aria-pressed", x === b)); m.dataset.only = b.dataset.v; }); }
  }

  // every promise as one dot. The table underneath holds the numbers; without JavaScript it shows plain bars.
  const plot = $(".plot");
  if (plot) {
    const boot = () => get("dots.json").then(d => {
      const css = getComputedStyle(document.body), ink = d.topics.map(t => css.getPropertyValue("--" + t).trim()), grey = css.getPropertyValue("--held").trim(), dark = css.getPropertyValue("--ink").trim();
      const table = $(".bars", plot), first = $("tbody", table), tip = $(".tip", plot), cv = el("canvas", { "aria-hidden": "true" }), cx = cv.getContext("2d"), still = matchMedia("(prefers-reduced-motion:reduce)");
      const P = [...d.g.map(g => ({ c: d.c[g[0]], id: g[1], n: g[2], t: g[3], l: g[4], y: g[5] })).sort((a, b) => a.t - b.t || (a.c[1] < b.c[1] ? -1 : 1)), ...Array.from({ length: d.held }, () => ({ held: true }))];
      const span = [["Before 2020", 1, 2019], ["2020", 2020, 2020], ["2021 to 2024", 2021, 2024], ["2025", 2025, 2025], ["2026 to 2029", 2026, 2029], ["2030", 2030, 2030], ["After 2030", 2031, 9999], ["No date", 0, 0]], sect = Object.keys(d.sectors);
      const views = { label: { of: p => p.held ? d.labels.length : p.l }, due: { rows: span.map(s => [s[0], s[1] ? "" : "due=none"]), of: p => p.held ? span.length : span.findIndex(s => p.y >= s[1] && p.y <= s[2]) },
        sector: { rows: sect.map(s => [d.sectors[s], "sector=" + s]), of: p => p.held ? sect.length : sect.indexOf(p.c[2]) }, topic: { rows: d.topics.map(t => [cap(t), ""]), of: p => p.held ? d.topics.length : p.t } };
      const body = k => { if (k === "label") return first; const v = views[k]; if (v.body) return v.body; const n = Array(v.rows.length + 1).fill(0); P.forEach(p => n[v.of(p)]++);
        return v.body = el("tbody", {}, ...[...v.rows, ["Held back", ""]].map((r, i) => el("tr", {}, el("th", { scope: "row" }, el("span", {}, r[1] ? el("a", { href: "explore.html?" + r[1], text: r[0] }) : r[0], ...(i === v.rows.length ? [el("small", { text: "Not shown, because the two readings disagreed or a page was unclear." })] : []))), el("td", { class: "c", text: n[i].toLocaleString("en") }), el("td", { class: "p" })))); };
      let now = "label", pitch = 6, at = null, raf = 0;
      const draw = pos => { cx.clearRect(0, 0, cv.width, cv.height); const s = devicePixelRatio || 1, rad = pitch * .4 * s; let last; cx.beginPath();
        P.forEach((p, i) => { const col = p.held ? grey : ink[p.t]; if (col !== last) { if (last) cx.fill(); cx.beginPath(); cx.fillStyle = last = col; } const x = pos[i * 2] * s, y = pos[i * 2 + 1] * s; cx.moveTo(x + rad, y); cx.arc(x, y, rad, 0, 7); }); cx.fill(); };
      const lay = () => { const tb = body(now), cells = $$(".p", tb), n = cells.map(() => 0), of = P.map(views[now].of); of.forEach(k => n[k]++); if ($("tbody", table) !== tb) $("tbody", table).replaceWith(tb);
        const w = cells[0].clientWidth; pitch = w < 500 ? 5 : w < 700 ? 6 : 7; const H = Math.max(4, Math.ceil(Math.max(...n) / Math.floor(w / pitch))); cells.forEach((c, i) => c.style.height = n[i] ? H * pitch + "px" : "");
        const o = plot.getBoundingClientRect(), s = devicePixelRatio || 1, box = cells.map(c => { const r = c.getBoundingClientRect(); return [r.left - o.left, r.top - o.top + (r.height - H * pitch) / 2]; }), k = cells.map(() => 0), to = new Float32Array(P.length * 2);
        cv.width = o.width * s; cv.height = o.height * s; cv.style.width = o.width + "px"; cv.style.height = o.height + "px";
        P.forEach((_, i) => { const g = of[i], j = k[g]++; to[i * 2] = box[g][0] + (Math.floor(j / H) + .5) * pitch; to[i * 2 + 1] = box[g][1] + (j % H + .5) * pitch; }); return to; };
      let met = false; const go = move => { if (!met) return; cancelAnimationFrame(raf); const from = at, to = lay(); at = to; if (!move || !from || still.matches) return draw(to);
        const t0 = performance.now(), cur = new Float32Array(to.length), step = t => { let busy = false; for (let i = 0; i < P.length; i++) { const u = Math.min(1, Math.max(0, (t - t0 - i * .06) / 620)), e = u < .5 ? 8 * u ** 4 : 1 - (-2 * u + 2) ** 4 / 2; busy ||= u < 1; cur[i * 2] = from[i * 2] + (to[i * 2] - from[i * 2]) * e; cur[i * 2 + 1] = from[i * 2 + 1] + (to[i * 2 + 1] - from[i * 2 + 1]) * e; } draw(cur); if (busy) raf = requestAnimationFrame(step); }; raf = requestAnimationFrame(step); };
      plot.classList.add("live"); plot.prepend(cv); const bar = $(".dotbar"); bar.hidden = false; $("#howto").hidden = false;
      if (still.matches) { met = true; go(); } else { const to = lay(), w = cv.clientWidth, x0 = $$(".p", first)[0].getBoundingClientRect().left - plot.getBoundingClientRect().left, h = cv.clientHeight; at = to.map((_, i) => i % 2 ? Math.random() * h : x0 + Math.random() * (w - x0)); draw(at);
        const eye = new IntersectionObserver(l => { if (l.some(x => x.isIntersecting)) { eye.disconnect(); met = true; go(true); } }, { rootMargin: "0px 0px -35% 0px" }); eye.observe(plot); }
      bar.addEventListener("click", e => { const b = e.target.closest("button"); if (!b || b.dataset.v === now) return; $$("button", bar).forEach(x => x.setAttribute("aria-pressed", x === b)); now = b.dataset.v; tip.hidden = true; go(e.detail > 0); });
      let wide = innerWidth, t; addEventListener("resize", () => { if (innerWidth === wide) return; wide = innerWidth; clearTimeout(t); t = setTimeout(go, 100); }); document.fonts?.ready.then(() => go());
      let on = -1; const find = e => { const r = plot.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top; let best = -1, m = (pitch * 1.1) ** 2; for (let i = 0; i < P.length; i++) { const q = (at[i * 2] - x) ** 2 + (at[i * 2 + 1] - y) ** 2; if (q < m) { m = q; best = i; } } return best; };
      const url = p => `company/${p.c[0]}.html#${p.id}`;
      const show = e => { if (!met) return; const i = find(e); if (i === on) { if (i >= 0) place(tip, plot, e); return; } on = i; tip.hidden = i < 0; plot.style.cursor = i >= 0 && !P[i].held ? "pointer" : ""; draw(at); if (i < 0) return; const p = P[i], s = devicePixelRatio || 1;
        cx.beginPath(); cx.fillStyle = dark; cx.arc(at[i * 2] * s, at[i * 2 + 1] * s, pitch * .85 * s, 0, 7); cx.fill();
        tip.replaceChildren(...(p.held ? [el("b", { text: "Held back" }), "The two readings disagreed or a page was unclear."] : [el("b", { text: p.c[1] }), p.n, el("br"), `${cap(d.labels[p.l])}, ${p.y ? "due " + p.y : "no date"}`, ...(mouse.matches ? [] : [el("br"), el("a", { href: url(p), text: "Read its history" })])])); place(tip, plot, e); };
      plot.addEventListener("pointermove", e => { if (e.pointerType === "mouse") show(e); }); plot.addEventListener("pointerleave", e => { if (e.pointerType !== "mouse") return; tip.hidden = true; if (on >= 0) { on = -1; draw(at); } });
      plot.addEventListener("click", e => { if (e.target.closest("a")) return; if (!mouse.matches) return show(e); const i = find(e); if (i >= 0 && !P[i].held) location.href = url(P[i]); });
    }).catch(() => {});
    new IntersectionObserver((x, o) => { if (x.some(y => y.isIntersecting)) { o.disconnect(); boot(); } }, { rootMargin: "600px" }).observe(plot);
  }

  // company search
  const box = $("#hits");
  if (box) {
    const q = $("#q"); let all, now = -1; const load = () => all ??= get("companies.json"); q.addEventListener("focus", load, { once: true });
    const pick = i => { now = i; $$("li", box).forEach((x, j) => x.setAttribute("aria-selected", i === j)); i < 0 ? q.removeAttribute("aria-activedescendant") : q.setAttribute("aria-activedescendant", "h" + i); };
    const show = v => { box.hidden = !v; q.setAttribute("aria-expanded", v); };
    q.addEventListener("input", async () => { const s = plain(q.value.trim()), l = await load(); if (s !== plain(q.value.trim())) return; const hit = s ? l.filter(c => plain(c[1]).includes(s)).sort((a, b) => plain(b[1]).startsWith(s) - plain(a[1]).startsWith(s)).slice(0, 7) : [];
      box.replaceChildren(...hit.map((c, i) => el("li", { role: "option", id: "h" + i, "data-c": c[0], "aria-selected": "false" }, c[1], el("span", { text: c[2] || "–" })))); show(hit.length > 0); pick(-1); });
    const go = li => location.href = `company/${li.dataset.c}.html`;
    q.addEventListener("keydown", e => { const li = $$("li", box); if (e.key === "Escape") return show(false); if (box.hidden) return; if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); pick((now + (e.key === "ArrowDown" ? 1 : li.length - 1 + (now < 0))) % li.length); } if (e.key === "Enter" && (now >= 0 || li.length === 1)) { e.preventDefault(); go(li[Math.max(now, 0)]); } });
    box.addEventListener("pointerdown", e => { const li = e.target.closest("li"); if (li) { e.preventDefault(); go(li); } });
    q.addEventListener("blur", () => show(false));
  }

  const lab = (g, y) => y === "2025" && g.l25 || g.l;
  const row = (g, co, y) => el("tr", {}, el("td", {}, tag(lab(g, y))), el("td", {}, el("a", { href: `company/${g.c}.html#${g.i}`, text: g.n }), el("small", { text: co[g.c][1] + (g.k ? ", tracing goal" : "") })), el("td", {}, ...g.t.map(t => el("span", { class: "tpc" }, el("i", { class: "sw t-" + t }), t))), el("td", { text: (lab(g, y) === g.l && g.ly) || g.d || "No date" }),
    el("td", {}, `“${g.q}” `, el("a", { class: "src", href: g.u, rel: "noopener", text: `${g.s}${g.s.includes(g.y) ? "" : ", " + g.y}, p. ${g.p}` })));
  const say = n => n.toLocaleString("en") + (n === 1 ? " promise" : " promises");
  const broken = "The data did not load. Check your connection and reload the page.";

  // explore
  const ex = $("#ex");
  if (ex) get("goals.json").then(d => {
    const co = Object.fromEntries(d.companies.map(c => [c[0], c])), by = { "": () => 0, soon: (a, b) => (a.d || 9999) - (b.d || 9999), late: (a, b) => (b.d || 0) - (a.d || 0) }; d.goals.sort((a, b) => plain(co[a.c][1]) < plain(co[b.c][1]) ? -1 : a.c === b.c ? 0 : 1); const hay = d.goals.map(g => plain(`${co[g.c][1]} ${g.n} ${g.q}${g.k ? " tracing goal" : ""}`)); let hit = [], shown = 0;
    const more = () => { $("#rows").append(...hit.slice(shown, shown + 50).map(g => row(g, co, ex.elements.due.value))); shown += 50; $("#more").hidden = shown >= hit.length; };
    const run = push => { const v = Object.fromEntries(new FormData(ex)), w = plain(v.q).split(/\s+/).filter(Boolean);
      hit = d.goals.filter((g, i) => (!v.topic || g.t.includes(v.topic)) && (!v.sector || co[g.c][2] === v.sector) && (!v.label || lab(g, v.due) === v.label) && (!v.due || (v.due === "none" ? !g.d : g.ds.includes(+v.due))) && w.every(x => hay[i].includes(x))).sort(by[v.sort] || by[""]);
      $("#clear").hidden = !Object.entries(v).some(x => x[0] !== "sort" && x[1]);
      $("#rows").replaceChildren(); shown = 0; more(); $("#n").textContent = hit.length ? say(hit.length) : "No promise matches. Try fewer filters."; $("#dl").disabled = !hit.length;
      if (push) { const p = new URLSearchParams(Object.entries(v).filter(x => x[1])); history.replaceState(null, "", p.size ? "?" + p : location.pathname); } };
    new URLSearchParams(location.search).forEach((v, k) => { if (ex.elements[k]) ex.elements[k].value = v; });
    let t; ex.addEventListener("input", () => { clearTimeout(t); t = setTimeout(() => run(true), 120); }); ex.addEventListener("submit", e => { e.preventDefault(); run(true); }); $("#sort").addEventListener("input", () => run(true)); $("#clear").addEventListener("click", () => { for (const x of ex.elements) if (x.name && x.name !== "sort") x.value = ""; run(true); $("#q").focus(); });
    $("#more").addEventListener("click", more); run(false);
    $("#dl").addEventListener("click", () => { const c = s => `"${String(s).replaceAll('"', '""')}"`, t = [["promise_id", "company", "promise", "topics", "label", "label_year", "deadline_year", "latest_quote", "document", "page", "link"], ...hit.map(g => [g.i, co[g.c][1], g.n, g.t.join("; "), g.l, g.ly || "same", g.d || "not found", g.q, g.s, g.p, g.u])].map(r => r.map(c).join(",")).join("\r\n");
      const a = el("a", { href: URL.createObjectURL(new Blob(["\ufeff" + t], { type: "text/csv" })), download: "promise-ledger-results.csv" }); a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1e3); });
  }).catch(() => $("#n").textContent = broken);

  // ask: match the question against the dataset, and say so when a part of it was not understood
  const ask = $("#ask");
  if (ask) {
    const out = $("#ans"), S = { food: /\b(food|drinks?|beverages?)\b(?! waste)/, household: /\b(household|beauty|cosmetics?)\b/, retail: /\b(retail(ers?)?|supermarkets?|shops?|stores?)\b/, clothing: /\b(cloth(es|ing)|fashion|apparel)\b/, packaging: /\bpackaging (makers?|companies|producers?)\b/ };
    const T = { plastic: /\bplastics?\b/, packaging: /\bpackag(ing|es?)\b(?! (makers?|companies|producers?))/, waste: /\b(waste|landfill)\b/, water: /\bwater\b/, nature: /\bnature\b/ };
    const L = { "deadline moved": /\b(mov(e|ed|ing)|delay(ed|s)?|extend(ed|s)?|postponed?|push(ed)? back|later)\b/, replaced: /\breplac(e|ed|es|ing)\b/, revised: /\b(revis(e|ed|es|ing)|chang(e|ed|es|ing)|reword(ed)?)\b/, "partly met": /\bpart(ly|ially) (met|meet)\b/, missed: /\b(miss(ed|es|ing)?|fail(ed|s)?|fall short|fell short|not (meet|met))\b/, met: /\b(met|meet|achiev(e|ed|es)|reach(ed)?|kept|keep|hit)\b/, "no longer mentioned": /\b(disappear(ed)?|no longer|dropped|stopped|vanish(ed)?|abandon(ed)?)\b/, "in progress": /\b(in progress|on track|still due|ongoing)\b/, unclear: /\bunclear\b/ };
    const stop = new Set("a about all and any are as at be been by can company companies deadline deadlines did do does due for from goal goals had has have how in is it its made make many me much not of on or out over promise promised promises say said show shown target targets tell that the their them there these they this to was were what when where which who why will with would you year years happened happen most least more fewest fewer best worst highest lowest rank ranked ranking number".split(" "));
    const run = d => { const raw = new URLSearchParams(location.search).get("q") || ""; if (!raw.trim()) return; $("#aq").value = raw; let q = " " + plain(raw).replace(/[^\w\s&'-]/g, " ").replace(/\s+/g, " ") + " ";
      const co = Object.fromEntries(d.companies.map(c => [c[0], c])), used = [], take = r => { const m = q.match(r); if (!m) return false; used.push(m[0]); return true; };
      const keys = c => [plain(c[1]), plain(c[1].split(" (")[0]), ...[...c[1].matchAll(/\(([^)]+)\)/g)].map(m => plain(m[1])), ...plain(c[1]).replace(/[()]/g, "").split(/[\s/]+/).slice(0, 1)].map(x => x.replace(/[^\w\s&'-]/g, "")).filter(x => x.length > 2 && !["international", "home", "next", "target", "gap", "coca-cola", "church", "packaging", "graphic", "associated", "fast", "nine"].includes(x));
      const alias = { "p&g": "pg", "coca-cola": "cocacola", "coke": "cocacola", "home depot": "homedepot", "h&m": "hm", "lvmh": "dior" }; let cs = [];
      for (const c of d.companies) for (const k of keys(c)) if (q.includes(` ${k} `) || q.includes(` ${k}'s `) || q.includes(` ${k}s `)) { cs.push(c[0]); used.push(k); if (k.includes(" ")) q = q.replace(k, " "); break; }
      for (const [k, v] of Object.entries(alias)) if (co[v] && q.includes(k) && !cs.includes(v)) { cs.push(v); used.push(k); }
      for (const [w, v] of [["Next", "next"], ["Target", "target"], ["Gap", "gap"]]) if (new RegExp(`\\b${w}\\b(?! (year|report))`).test(raw.replace(/^\w+/, x => x === w && !/^(Next|Target|Gap)('s)? /.test(raw) ? "" : x))) { cs.push(v); used.push(v); }
      const years = [...new Set((q.match(/\b20[1-5]\d\b/g) || []).map(Number))], tp = Object.keys(T).filter(k => take(T[k])), se = Object.keys(S).filter(k => take(S[k])), lb = [];
      for (const k of Object.keys(L)) if (!(k === "met" && (lb.includes("missed") || lb.includes("partly met"))) && take(L[k])) lb.push(k);
      const known = used.join(" ").split(/\s+/).map(x => x.replace(/'s$/, "")), left = q.trim().split(" ").map(w => w.replace(/'s$/, "")).filter(w => w.length > 1 && !stop.has(w) && !known.includes(w) && !years.includes(+w));
      const hay = g => plain(`${g.n} ${g.q}${g.k ? " tracing goal" : ""}`), has = left.filter(w => d.goals.some(g => hay(g).includes(w))), lost = left.filter(w => !has.includes(w));
      const nothing = (t, s) => out.replaceChildren(el("h2", { text: t }), el("p", { class: "hint", text: s }));
      if (!cs.length && !tp.length && !se.length && !lb.length && !years.length && !has.length) return nothing("I don’t know.", "Nothing in the question matches a company, topic, year or label in this dataset.");
      if (lost.length && !cs.length && !tp.length) return nothing("I don’t know.", `“${lost.join(" ")}” does not appear in the dataset.`);
      const near = d.goals.filter(g => (!cs.length || cs.includes(g.c)) && (!se.length || se.includes(co[g.c][2])) && (!tp.length || tp.some(t => g.t.includes(t))) && (!years.length || years.some(y => g.ds.includes(y))) && has.every(w => hay(g).includes(w))), hit = near.filter(g => !lb.length || lb.includes(g.l) || lb.some(l => g.h.includes(l)));
      const read = [cs.map(c => co[c][1]).join(" or "), se.map(s => s + " companies").join(" or "), tp.join(" or "), lb.map(l => `“${l}”`).join(" or "), years.length && "due " + years.join(" or "), has.length && `mentions ${has.join(", ")}`].filter(Boolean).join("; ");
      const wait = near.filter(g => g.l === "waiting for review" && !hit.includes(g)).length;
      const note = [`Searched for: ${read}.`, lost.length ? `Ignored “${lost.join(" ")}”, which is not in the dataset.` : "", cs.some(c => !co[c][4]) ? "We have not read any reports from that company." : "", /\b(most|least|fewest|best|worst|highest|lowest|rank(ed|ing)?|how many)\b/.test(plain(raw)) ? "This search lists promises. It does not count or rank companies." : "", /\b(carbon|climate|emissions?|energy|net[- ]zero|renewables?)\b/.test(plain(raw)) ? "This site leaves out carbon and energy goals." : "", lb.length && wait ? `Another ${say(wait)} that ${wait === 1 ? "matches" : "match"} the rest of the question ${wait === 1 ? "has" : "have"} no settled label yet.` : ""].filter(Boolean).join(" ");
      if (!hit.length) return cs.length || tp.length || se.length ? nothing("Nothing found.", note) : nothing("I don’t know.", "No promise in this dataset matches that question. It covers plastic, packaging, waste, water and nature promises by large companies.");
      const n = new Set(hit.map(g => g.c)).size, body = el("tbody"); body.append(...hit.slice(0, 40).map(g => row(g, co)));
      const t = el("table", { class: "res-t" }); t.innerHTML = "<thead><tr><th>Label</th><th>Promise</th><th>Topic</th><th>Due</th><th>Latest wording</th></tr></thead>"; t.append(body);
      $(".try").hidden = true; out.replaceChildren(el("h2", { text: `${say(hit.length)} from ${n === 1 ? co[hit[0].c][1] : n + " companies"}.` }), el("p", { class: "hint", text: note + (hit.length > 40 ? " The first 40 are below." : "") }), t); };
    if (location.search) get("goals.json").then(run).catch(() => out.replaceChildren(el("p", { text: broken })));
  }
  /* updates: say so if the weekly check has stopped */
  const ran = document.getElementById("ran"), stale = document.getElementById("late");
  if (ran && stale && Date.now() - Date.parse(ran.dateTime) > 22 * 864e5) stale.hidden = false;
})();
