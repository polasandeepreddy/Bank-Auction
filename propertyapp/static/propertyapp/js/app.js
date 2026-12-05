/* Bank Auctions front-end behaviour. No build step, no framework. */
(function () {
    'use strict';

    const cfg = document.body.dataset;
    const $ = (sel, root = document) => root.querySelector(sel);
    const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

    const store = {
        get(key, fallback) {
            try { return JSON.parse(localStorage.getItem('ba:' + key)) ?? fallback; }
            catch (e) { return fallback; }
        },
        set(key, value) {
            try { localStorage.setItem('ba:' + key, JSON.stringify(value)); } catch (e) { /* storage blocked */ }
        }
    };

    const esc = (value) => String(value ?? '').replace(/[&<>"']/g,
        (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

    function debounce(fn, wait) {
        let timer;
        return (...args) => { clearTimeout(timer); timer = setTimeout(() => fn(...args), wait); };
    }

    const inr = (amount) => '₹ ' + Math.round(amount).toLocaleString('en-IN');

    function toast(message, type = 'info') {
        const icons = { success: 'check-circle-fill', error: 'exclamation-octagon-fill', info: 'info-circle-fill' };
        const el = document.createElement('div');
        el.className = 'toast-msg ' + type;
        el.setAttribute('role', type === 'error' ? 'alert' : 'status');
        el.innerHTML = `<i class="bi bi-${icons[type]}"></i><span>${esc(message)}</span>`;
        $('#toasts').appendChild(el);
        setTimeout(() => el.remove(), type === 'error' ? 8000 : 4000);
    }

    async function getJSON(url) {
        const res = await fetch(url, { headers: { Accept: 'application/json' } });
        if (!res.ok) throw new Error('HTTP ' + res.status);
        return res.json();
    }

    const listings = (list) => list.length
        ? getJSON(cfg.listingsUrl + '?ids=' + list.join(',')).then((d) => d.results)
        : Promise.resolve([]);

    /* Theme */
    function paintThemeButton() {
        const dark = document.documentElement.dataset.bsTheme === 'dark';
        $$('[data-theme-toggle] i').forEach((i) => { i.className = 'bi bi-' + (dark ? 'sun' : 'moon-stars'); });
    }

    /* Watchlist and compare */
    const ids = (key) => store.get(key, []);

    function paintSelections() {
        const watch = ids('watch');
        const compare = ids('compare');
        $$('[data-watch]').forEach((btn) => {
            const on = watch.includes(Number(btn.dataset.watch));
            btn.classList.toggle('active', on);
            btn.setAttribute('aria-pressed', on);
            const icon = $('i', btn);
            if (icon) icon.className = 'bi bi-heart' + (on ? '-fill' : '');
            const label = $('[data-label]', btn);
            if (label) label.textContent = on ? 'Saved' : 'Save';
        });
        $$('[data-compare]').forEach((btn) => {
            const on = compare.includes(Number(btn.dataset.compare));
            btn.classList.toggle('active', on);
            btn.setAttribute('aria-pressed', on);
        });
        $$('[data-watch-count]').forEach((el) => { el.textContent = watch.length || ''; });
        const tray = $('#compare-tray');
        tray.classList.toggle('show', compare.length > 0 && !$('#compare-root'));
        $('[data-compare-count]', tray).textContent = compare.length;
    }

    function toggleId(key, id) {
        let list = ids(key);
        const had = list.includes(id);
        if (had) {
            list = list.filter((x) => x !== id);
        } else {
            if (key === 'compare' && list.length >= 3) { toast('You can compare up to 3 properties. Remove one first.', 'error'); return; }
            list = [id, ...list].slice(0, 48);
        }
        store.set(key, list);
        if (key === 'watch') toast(had ? 'Removed from your watchlist' : 'Saved to your watchlist on this device', had ? 'info' : 'success');
        paintSelections();
        document.dispatchEvent(new CustomEvent('ba:' + key));
    }

    /* Cards rendered in the browser */
    function statusOf(start, end, now = Date.now()) {
        if (now < start) return 'upcoming';
        return now <= end ? 'live' : 'closed';
    }

    function cardHTML(p) {
        const status = statusOf(Date.parse(p.start), Date.parse(p.end));
        const img = p.image ? `<img src="${esc(p.image)}" alt="" loading="lazy">` : '';
        const label = { live: 'Live Auction', upcoming: 'Upcoming Auction', closed: 'Auction Closed' }[status];
        const enquire = `${cfg.contactUrl}?ref=${encodeURIComponent(p.auction_id)}&interested=1`;
        const action = status === 'closed'
            ? `<a class="btn btn-brand" href="${esc(enquire)}">Interested</a>`
            : `<a class="btn btn-brand" href="${esc(p.url)}">View Auction</a>`;
        const day = new Date(p.start).toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric', timeZone: 'Asia/Kolkata' });
        return `<article class="lot">
          <div class="lot-media">
            <div class="lot-fallback"><i class="bi bi-building"></i></div>${img}
            <div class="ribbons"><span class="ribbon ${status}">${label}</span></div>
          </div>
          <div class="lot-body">
            <div class="lot-head">
              <div class="min-w-0"><h3 class="lot-title"><a href="${esc(p.url)}">${esc(p.title)}</a></h3><div class="listing-id">Property ID: ${esc(p.auction_id)}</div></div>
              <div class="card-tools">
                <button type="button" class="icon-btn" data-watch="${p.id}" aria-label="Save to watchlist" title="Save"><i class="bi bi-heart"></i></button>
                <button type="button" class="icon-btn" data-compare="${p.id}" aria-label="Add to compare" title="Compare"><i class="bi bi-arrow-left-right"></i></button>
              </div>
            </div>
            <div class="lot-figs"><div><span>Auction date</span><strong>${esc(day)}</strong></div><div><span>EMD</span><strong>${esc(p.emd_label)}</strong></div></div>
            <div class="lot-time" data-countdown data-start="${esc(p.start)}" data-end="${esc(p.end)}"><span data-countdown-text></span><div class="bar"><i></i></div></div>
            <div class="lot-price">${esc(p.reserve_label)}</div>
            <div class="lot-buttons"><a class="btn btn-outline-accent" href="${esc(p.url)}">View Details</a>${action}</div>
          </div>
          <div class="lot-foot"><span><i class="bi bi-bank"></i>${esc(p.bank)}</span><span><i class="bi bi-geo-alt"></i>${esc(p.city)}</span></div>
        </article>`;
    }

    function hydrate(root = document) {
        $$('.lot-media img', root).forEach((img) => {
            if (img.complete && !img.naturalWidth && img.loading !== 'lazy') img.remove();
            else img.addEventListener('error', () => img.remove(), { once: true });
        });
        paintSelections();
        tick();
    }

    /* Countdowns */
    function parts(ms) {
        const s = Math.max(0, Math.floor(ms / 1000));
        return { d: Math.floor(s / 86400), h: Math.floor(s / 3600) % 24, m: Math.floor(s / 60) % 60, s: s % 60 };
    }

    const pad = (n) => String(n).padStart(2, '0');
    const dateText = (t) => new Date(t).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' });

    function tick() {
        const now = Date.now();
        $$('[data-countdown]').forEach((el) => {
            const start = Date.parse(el.dataset.start);
            const end = Date.parse(el.dataset.end);
            const status = statusOf(start, end, now);
            const p = parts((status === 'upcoming' ? start : end) - now);
            const text = $('[data-countdown-text]', el);
            if (text) {
                const span = p.d ? `${p.d}d ${p.h}h ${p.m}m` : `${pad(p.h)}:${pad(p.m)}:${pad(p.s)}`;
                text.innerHTML = status === 'closed'
                    ? `<span class="text-muted">Auction closed on ${dateText(end)}</span>`
                    : `<span class="text-muted">${status === 'live' ? 'Ends in' : 'Starts in'}</span> <strong>${span}</strong>`;
            }
            const bar = $('.bar i', el);
            if (bar) bar.style.width = (status === 'live' ? ((now - start) / (end - start)) * 100 : status === 'closed' ? 100 : 0) + '%';
            if (el.hasAttribute('data-countdown-large')) {
                $('[data-countdown-heading]', el).textContent = status === 'live' ? 'Live now. Bidding closes in'
                    : status === 'upcoming' ? 'Bidding opens in' : `This auction closed on ${dateText(end)}`;
                const grid = $('.countdown', el);
                grid.hidden = status === 'closed';
                ['d', 'h', 'm', 's'].forEach((k) => { $(`[data-unit="${k}"]`, grid).textContent = pad(p[k]); });
            }
        });
    }

    /* Suggestions */
    const suggest = (q) => getJSON(cfg.suggestUrl + '?q=' + encodeURIComponent(q)).then((d) => d.results);

    function arrowKeys(input, container) {
        input.addEventListener('keydown', (e) => {
            const links = $$('a', container);
            if (!links.length) return;
            let i = links.findIndex((a) => a.classList.contains('is-active'));
            if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
                e.preventDefault();
                if (i < 0) i = e.key === 'ArrowDown' ? 0 : links.length - 1;
                else i = (i + (e.key === 'ArrowDown' ? 1 : -1) + links.length) % links.length;
                links.forEach((a, n) => a.classList.toggle('is-active', n === i));
                links[i].scrollIntoView({ block: 'nearest' });
            } else if (e.key === 'Enter' && i >= 0) {
                e.preventDefault();
                links[i].click();
            }
        });
    }

    function initHeroSearch() {
        $$('[data-suggest]').forEach((input) => {
            const form = input.closest('form');
            const box = $('.suggest', form);
            const run = debounce(async () => {
                const q = input.value.trim();
                if (q.length < 2) { box.innerHTML = ''; return; }
                try {
                    const results = await suggest(q);
                    if (input.value.trim() !== q) return;
                    box.innerHTML = results.length
                        ? results.map((p) => `<a href="${esc(p.url)}"><span>${esc(p.title)}<small>${esc(p.city)} · ${esc(p.bank)}</small></span><strong class="text-nowrap">${esc(p.reserve_label)}</strong></a>`).join('')
                        : '<div class="suggest-empty">No matches. Press Enter to search everything.</div>';
                } catch (e) { box.innerHTML = ''; }
            }, 220);
            input.addEventListener('input', run);
            input.addEventListener('keydown', (e) => { if (e.key === 'Escape') box.innerHTML = ''; });
            arrowKeys(input, box);
            document.addEventListener('click', (e) => { if (!form.contains(e.target)) box.innerHTML = ''; });
        });
    }

    function initVoice() {
        const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
        $$('[data-voice]').forEach((btn) => {
            if (!Recognition) { btn.hidden = true; return; }
            btn.addEventListener('click', () => {
                if (btn.classList.contains('listening')) return;
                const input = $('input[type="search"]', btn.closest('form'));
                const rec = new Recognition();
                rec.lang = 'en-IN';
                rec.onresult = (e) => {
                    input.value = e.results[0][0].transcript.replace(/\.$/, '');
                    input.dispatchEvent(new Event('input', { bubbles: true }));
                    input.focus();
                };
                rec.onerror = () => toast('Voice search did not work. Check microphone permission.', 'error');
                rec.onend = () => btn.classList.remove('listening');
                btn.classList.add('listening');
                rec.start();
            });
        });
    }

    function initPalette() {
        const node = $('#palette');
        if (!window.bootstrap) return;
        const modal = bootstrap.Modal.getOrCreateInstance(node);
        const input = $('input', node);
        const list = $('.palette-list', node);
        const pages = JSON.parse($('#palette-pages').textContent);
        const row = (href, icon, title, sub) => `<a href="${esc(href)}"><i class="bi bi-${icon}"></i><span>${esc(title)}${sub ? `<small>${esc(sub)}</small>` : ''}</span></a>`;

        function render(q, results) {
            const matched = pages.filter((p) => p.title.toLowerCase().includes(q.toLowerCase()));
            let html = '';
            if (results.length) html += '<h6>Properties</h6>' + results.map((p) => row(p.url, 'building', p.title, `${p.city} · ${p.reserve_label}`)).join('');
            if (q) html += row(cfg.exploreUrl + '?q=' + encodeURIComponent(q), 'search', `Search all properties for “${q}”`);
            if (matched.length) html += '<h6>Go to</h6>' + matched.map((p) => row(p.url, p.icon, p.title)).join('');
            list.innerHTML = html;
            const first = $('a', list);
            if (first) first.classList.add('is-active');
        }

        const run = debounce(async () => {
            const q = input.value.trim();
            let results = [];
            if (q.length >= 2) { try { results = await suggest(q); } catch (e) { /* offline */ } }
            if (input.value.trim() === q) render(q, results);
        }, 200);

        input.addEventListener('input', run);
        arrowKeys(input, list);
        // Clear before it opens, so anything typed while it fades in is kept.
        node.addEventListener('show.bs.modal', () => { input.value = ''; render('', []); });
        node.addEventListener('shown.bs.modal', () => input.focus());
        $$('[data-open-palette]').forEach((b) => b.addEventListener('click', () => modal.show()));
        document.addEventListener('keydown', (e) => {
            const typing = /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName);
            if ((e.key.toLowerCase() === 'k' && (e.ctrlKey || e.metaKey)) || (e.key === '/' && !typing)) {
                e.preventDefault();
                modal.show();
            }
        });
    }

    /* Motion */
    let revealer;
    function initReveal() {
        const items = $$('.reveal:not(.in)');
        if (!('IntersectionObserver' in window)) { items.forEach((el) => el.classList.add('in')); return; }
        revealer = revealer || new IntersectionObserver((entries) => entries.forEach((entry) => {
            if (entry.isIntersecting) { entry.target.classList.add('in'); revealer.unobserve(entry.target); }
        }), { rootMargin: '0px 0px -30px 0px' });
        items.forEach((el) => revealer.observe(el));
    }

    function initCountUp() {
        if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
        $$('[data-count]').forEach((el) => {
            const target = Number(el.dataset.count);
            if (!target) return;
            const began = performance.now();
            requestAnimationFrame(function step(t) {
                const k = Math.max(0, Math.min(1, (t - began) / 1100));
                el.textContent = Math.round(target * (1 - Math.pow(1 - k, 3))).toLocaleString('en-IN');
                if (k < 1) requestAnimationFrame(step);
            });
        });
    }

    function initScroll() {
        const bar = $('#scroll-progress');
        const top = $('#to-top');
        const onScroll = () => {
            const max = document.documentElement.scrollHeight - innerHeight;
            bar.style.width = (max > 0 ? (scrollY / max) * 100 : 0) + '%';
            top.classList.toggle('show', scrollY > 600);
        };
        addEventListener('scroll', onScroll, { passive: true });
        top.addEventListener('click', () => scrollTo({ top: 0 }));
        onScroll();
    }

    function initViewToggle() {
        const grid = $('[data-infinite]');
        const buttons = $$('[data-view]');
        if (!grid || !buttons.length) return;
        const apply = (view) => {
            grid.classList.toggle('list', view === 'list');
            buttons.forEach((b) => b.classList.toggle('active', b.dataset.view === view));
        };
        buttons.forEach((b) => b.addEventListener('click', () => { apply(b.dataset.view); store.set('view', b.dataset.view); }));
        apply(store.get('view', 'grid'));
    }

    function initSavedSearches() {
        const box = $('#saved-searches');
        const save = $('[data-save-search]');
        const paint = () => {
            if (!box) return;
            const all = store.get('searches', []);
            box.closest('[data-saved-wrap]').hidden = !all.length;
            box.innerHTML = all.map((s, i) => `<span class="chip"><a href="${esc(cfg.exploreUrl + s.query)}">${esc(s.name)}</a><button type="button" class="btn-close" style="font-size:.55rem" data-drop-search="${i}" aria-label="Delete saved search"></button></span>`).join('');
        };
        if (save) save.addEventListener('click', () => {
            const params = new URLSearchParams(new FormData(save.form));
            Array.from(params.entries()).forEach(([k, v]) => { if (!v || k === 'sort') params.delete(k); });
            if (!params.toString()) { toast('Choose a filter or search first, then save it.', 'info'); return; }
            const name = Array.from(params.entries()).map(([k, v]) => {
                const field = save.form.elements[k];
                if (field && field.tagName === 'SELECT') return field.selectedOptions[0].textContent.trim();
                const radio = $(`input[type="radio"][name="${k}"]:checked`, save.form);
                return radio ? (radio.dataset.name || radio.nextElementSibling.textContent.trim()) : v;
            }).join(' · ');
            const query = '?' + params.toString();
            const all = store.get('searches', []).filter((s) => s.query !== query);
            store.set('searches', [{ name: name.slice(0, 60), query }, ...all].slice(0, 6));
            toast('Search saved on this device', 'success');
            paint();
        });
        if (box) box.addEventListener('click', (e) => {
            const drop = e.target.closest('[data-drop-search]');
            if (!drop) return;
            const all = store.get('searches', []);
            all.splice(Number(drop.dataset.dropSearch), 1);
            store.set('searches', all);
            paint();
        });
        paint();
    }

    /* One-line listing, used for recently viewed properties */
    function rowHTML(p) {
        const status = statusOf(Date.parse(p.start), Date.parse(p.end));
        const img = p.image ? `<img src="${esc(p.image)}" alt="" loading="lazy">` : '';
        const label = { live: 'Live', upcoming: 'Upcoming', closed: 'Closed' }[status];
        return `<div class="deal">
          <a class="deal-photo lot-media" href="${esc(p.url)}" tabindex="-1" aria-hidden="true"><span class="lot-fallback"><i class="bi bi-building"></i></span>${img}</a>
          <div class="deal-info"><a class="deal-title" href="${esc(p.url)}">${esc(p.title)}</a><div class="deal-meta">${esc(p.city)} · ${esc(p.bank)} · ID ${esc(p.auction_id)}</div></div>
          <div class="deal-time"><span class="deal-status ${status}">${label}</span><div data-countdown data-start="${esc(p.start)}" data-end="${esc(p.end)}"><span data-countdown-text></span></div></div>
          <div class="deal-price">${esc(inr(p.reserve))}<small>Reserve price</small></div>
          <div class="deal-actions">
            <button type="button" class="icon-btn" data-watch="${p.id}" aria-label="Save to watchlist" title="Save"><i class="bi bi-heart"></i></button>
            <button type="button" class="icon-btn" data-compare="${p.id}" aria-label="Add to compare" title="Compare"><i class="bi bi-arrow-left-right"></i></button>
            <a class="btn btn-outline-accent btn-sm deal-go" href="${esc(p.url)}">View</a>
          </div>
        </div>`;
    }

    async function initRecent() {
        const marker = $('[data-property-id]');
        const current = marker ? Number(marker.dataset.propertyId) : 0;
        const wrap = $('#recent-wrap');
        const seen = ids('recent');
        if (current) store.set('recent', [current, ...seen.filter((id) => id !== current)].slice(0, 12));
        if (!wrap) return;
        try {
            const found = await listings(seen.filter((id) => id !== current).slice(0, 8));
            if (!found.length) return;
            wrap.hidden = false;
            $('[data-recent-list]', wrap).innerHTML = found.map(rowHTML).join('');
            hydrate(wrap);
        } catch (e) { /* section stays hidden */ }
    }

    function initWatchlist() {
        const root = $('#watch-root');
        if (!root) return;
        async function paint() {
            try {
                const wanted = ids('watch');
                const found = await listings(wanted);
                if (found.length !== wanted.length) { store.set('watch', found.map((p) => p.id)); }
                root.innerHTML = found.length ? found.map(cardHTML).join('')
                    : `<div class="empty"><i class="bi bi-bookmark-heart"></i><h2 class="h5 mt-3">Your watchlist is empty</h2><p class="text-muted">Tap the bookmark on any property to keep it here.</p><a class="btn btn-brand" href="${esc(cfg.exploreUrl)}">Explore properties</a></div>`;
                $('#watch-summary').textContent = found.length
                    ? `${found.length} saved · total reserve ${inr(found.reduce((t, p) => t + p.reserve, 0))} · total EMD ${inr(found.reduce((t, p) => t + p.emd, 0))}`
                    : '';
                hydrate(root);
            } catch (e) {
                root.innerHTML = '<div class="empty"><p class="mb-0">Could not load your watchlist. Refresh to try again.</p></div>';
            }
        }
        document.addEventListener('ba:watch', paint);
        paint();
    }

    function initCompare() {
        const root = $('#compare-root');
        if (!root) return;
        async function paint() {
            try {
                const found = await listings(ids('compare'));
                if (!found.length) {
                    store.set('compare', []);
                    root.innerHTML = `<div class="empty"><i class="bi bi-arrow-left-right"></i><h2 class="h5 mt-3">Nothing to compare yet</h2><p class="text-muted">Pick up to three properties using the compare button on any card.</p><a class="btn btn-brand" href="${esc(cfg.exploreUrl)}">Explore properties</a></div>`;
                    return;
                }
                const lowest = (key) => Math.min(...found.map((p) => p[key]));
                const line = (name, fn, key) => `<tr><th scope="row">${name}</th>${found.map((p) => `<td class="${key && found.length > 1 && p[key] === lowest(key) ? 'best' : ''}">${fn(p)}</td>`).join('')}</tr>`;
                const when = (v) => new Date(v).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' });
                root.innerHTML = `<div class="panel table-responsive"><table class="table compare-table align-middle mb-0">
                  <thead><tr><th></th>${found.map((p) => `<td><a class="fw-bold" href="${esc(p.url)}">${esc(p.title)}</a><div><button type="button" class="btn btn-sm btn-ghost mt-2" data-compare="${p.id}"><i class="bi bi-x"></i> Remove</button></div></td>`).join('')}</tr></thead>
                  <tbody>
                  ${line('Reserve price', (p) => esc(p.reserve_label), 'reserve')}
                  ${line('EMD', (p) => esc(p.emd_label), 'emd')}
                  ${line('City', (p) => `${esc(p.city)}, ${esc(p.state)}`)}
                  ${line('Category', (p) => esc(p.category))}
                  ${line('Bank', (p) => esc(p.bank))}
                  ${line('Auction starts', (p) => when(p.start))}
                  ${line('Auction ends', (p) => when(p.end))}
                  ${line('Status', (p) => `<span data-countdown data-start="${esc(p.start)}" data-end="${esc(p.end)}"><span data-countdown-text></span></span>`)}
                  </tbody></table></div><p class="text-muted small mt-2">Green cells mark the lowest reserve price and EMD.</p>`;
                hydrate(root);
            } catch (e) {
                root.innerHTML = '<div class="empty"><p class="mb-0">Could not load the comparison. Refresh to try again.</p></div>';
            }
        }
        document.addEventListener('ba:compare', paint);
        paint();
    }

    /* Detail page tools */
    function initCalculators() {
        const emi = $('#emi');
        if (emi) {
            const run = () => {
                const price = Math.max(0, Number($('#emi-price').value) || 0);
                const down = Number($('#emi-down').value);
                const rate = Number($('#emi-rate').value) / 1200;
                const months = Number($('#emi-years').value) * 12;
                const loan = price * (1 - down / 100);
                const monthly = rate ? loan * rate / (1 - Math.pow(1 + rate, -months)) : loan / months;
                $('#emi-down-out').textContent = `${down}% (${inr(price * down / 100)})`;
                $('#emi-rate-out').textContent = $('#emi-rate').value + '% a year';
                $('#emi-years-out').textContent = $('#emi-years').value + ' years';
                $('#emi-monthly').textContent = inr(monthly);
                $('#emi-loan').textContent = inr(loan);
                $('#emi-interest').textContent = inr(monthly * months - loan);
            };
            emi.addEventListener('input', run);
            run();
        }
        const bid = $('#bid-planner');
        if (bid && $('#bid-rounds')) {
            const reserve = Number(bid.dataset.reserve);
            const step = Number(bid.dataset.step);
            const emd = Number(bid.dataset.emd);
            const run = () => {
                const rounds = Number($('#bid-rounds').value);
                const amount = reserve + step * rounds;
                $('#bid-rounds-out').textContent = rounds;
                $('#bid-amount').textContent = inr(amount);
                $('#bid-over').textContent = inr(amount - reserve);
                $('#bid-balance').textContent = inr(Math.max(0, amount - emd));
            };
            bid.addEventListener('input', run);
            run();
        }
        const list = $('#checklist');
        if (list) {
            const key = 'check:' + list.dataset.id;
            const done = store.get(key, []);
            const boxes = $$('input', list);
            const paint = () => {
                const n = boxes.filter((b) => b.checked).length;
                $('#check-bar').style.width = (n / boxes.length) * 100 + '%';
                $('#check-text').textContent = `${n} of ${boxes.length} done`;
            };
            boxes.forEach((box, i) => {
                box.checked = done.includes(i);
                box.addEventListener('change', () => {
                    store.set(key, boxes.map((b, n) => (b.checked ? n : -1)).filter((n) => n >= 0));
                    paint();
                    if (boxes.every((b) => b.checked)) toast('Checklist complete.', 'success');
                });
            });
            paint();
        }
    }

    async function share(btn) {
        const url = new URL(btn.dataset.url || location.href, location.href).href;
        try {
            if (navigator.share) await navigator.share({ title: btn.dataset.title || document.title, url });
            else { await navigator.clipboard.writeText(url); toast('Link copied', 'success'); }
        } catch (e) {
            if (e.name !== 'AbortError') toast('Could not share this link', 'error');
        }
    }

    function initShareAndCalendar() {
        $$('[data-ics]').forEach((btn) => btn.addEventListener('click', () => {
            const stamp = (v) => new Date(v).toISOString().replace(/[-:]/g, '').replace(/\.\d{3}/, '');
            const clean = (v) => String(v).replace(/[\\;,]/g, '\\$&').replace(/\r?\n/g, ' ');
            const d = btn.dataset;
            const event = (uid, title, start, end) => ['BEGIN:VEVENT', 'UID:' + uid, 'DTSTAMP:' + stamp(Date.now()), 'DTSTART:' + stamp(start), 'DTEND:' + stamp(end), 'SUMMARY:' + clean(title), 'URL:' + location.href, 'BEGIN:VALARM', 'TRIGGER:-P1D', 'ACTION:DISPLAY', 'DESCRIPTION:' + clean(title), 'END:VALARM', 'END:VEVENT'];
            const text = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//Bank Auctions//EN',
                ...event(d.ref + '-emd@bankauctions', 'EMD deadline: ' + d.title, d.emd, d.emd),
                ...event(d.ref + '-auction@bankauctions', 'Auction: ' + d.title, d.start, d.end),
                'END:VCALENDAR'].join('\r\n');
            const link = document.createElement('a');
            link.href = URL.createObjectURL(new Blob([text], { type: 'text/calendar' }));
            link.download = 'auction-' + d.ref + '.ics';
            link.click();
            setTimeout(() => URL.revokeObjectURL(link.href), 1000);
        }));
    }

    function initZoom() {
        const stage = $('#zoom-stage');
        if (!stage) return;
        const img = $('img', stage);
        let scale = 1, x = 0, y = 0, from = null;
        const paint = () => { img.style.transform = `translate(${x}px, ${y}px) scale(${scale})`; };
        const reset = () => { scale = 1; x = 0; y = 0; paint(); };
        const zoom = (by) => { scale = Math.min(5, Math.max(1, scale + by)); if (scale === 1) { x = 0; y = 0; } paint(); };
        $$('[data-zoom]').forEach((b) => b.addEventListener('click', () => (b.dataset.zoom === 'reset' ? reset() : zoom(Number(b.dataset.zoom)))));
        stage.addEventListener('wheel', (e) => { e.preventDefault(); zoom(e.deltaY > 0 ? -0.25 : 0.25); }, { passive: false });
        stage.addEventListener('pointerdown', (e) => { if (scale > 1) { from = [e.clientX - x, e.clientY - y]; stage.setPointerCapture(e.pointerId); } });
        stage.addEventListener('pointermove', (e) => { if (from) { x = e.clientX - from[0]; y = e.clientY - from[1]; paint(); } });
        ['pointerup', 'pointercancel'].forEach((n) => stage.addEventListener(n, () => { from = null; }));
        $('#zoom-modal').addEventListener('show.bs.modal', reset);
    }

    /* Forms */
    function initForms() {
        $$('input[type="password"]').forEach((input) => {
            const wrap = document.createElement('div');
            wrap.className = 'pw-wrap';
            input.replaceWith(wrap);
            wrap.appendChild(input);
            const btn = document.createElement('button');
            btn.type = 'button';
            btn.className = 'pw-toggle';
            btn.setAttribute('aria-label', 'Show password');
            btn.innerHTML = '<i class="bi bi-eye"></i>';
            btn.addEventListener('click', () => {
                const show = input.type === 'password';
                input.type = show ? 'text' : 'password';
                btn.setAttribute('aria-label', show ? 'Hide password' : 'Show password');
                btn.innerHTML = `<i class="bi bi-eye${show ? '-slash' : ''}"></i>`;
            });
            wrap.appendChild(btn);
            if (input.hasAttribute('data-strength')) {
                const meter = document.createElement('div');
                meter.className = 'meter';
                meter.innerHTML = '<i></i>';
                const note = document.createElement('small');
                note.className = 'text-muted';
                wrap.after(meter, note);
                input.addEventListener('input', () => {
                    const v = input.value;
                    const score = [v.length >= 8, v.length >= 12, /[a-z]/.test(v) && /[A-Z]/.test(v), /\d/.test(v), /[^A-Za-z0-9]/.test(v)].filter(Boolean).length;
                    meter.firstChild.style.width = score * 20 + '%';
                    meter.firstChild.style.background = score < 3 ? 'var(--danger)' : score < 4 ? 'var(--gold)' : 'var(--live)';
                    note.textContent = !v ? '' : score < 3 ? 'Weak password' : score < 4 ? 'Fair password' : 'Strong password';
                });
            }
        });

        const otp = $$('.otp-row input');
        otp.forEach((input, i) => {
            input.addEventListener('input', () => {
                input.value = input.value.replace(/\D/g, '').slice(-1);
                if (input.value && otp[i + 1]) otp[i + 1].focus();
            });
            input.addEventListener('keydown', (e) => { if (e.key === 'Backspace' && !input.value && otp[i - 1]) otp[i - 1].focus(); });
            input.addEventListener('paste', (e) => {
                const digits = e.clipboardData.getData('text').replace(/\D/g, '').slice(0, otp.length);
                if (!digits) return;
                e.preventDefault();
                otp.forEach((box, n) => { box.value = digits[n] || ''; });
                otp[digits.length - 1].focus();
            });
        });

        $$('form[data-once]').forEach((form) => form.addEventListener('submit', () => {
            const btn = $('[type="submit"]', form);
            setTimeout(() => { btn.disabled = true; btn.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span>Please wait'; }, 0);
        }));
        addEventListener('pageshow', (e) => { if (e.persisted && $('form[data-once] [type="submit"]:disabled')) location.reload(); });

        if ($('[data-clear-draft]')) store.set('draft:' + $('[data-clear-draft]').dataset.clearDraft, {});
        const draft = $('form[data-draft]');
        if (draft) {
            const key = 'draft:' + draft.dataset.draft;
            const fields = $$('input[type="text"], input[type="email"], textarea', draft);
            const saved = store.get(key, {});
            fields.forEach((f) => { if (!f.value && saved[f.name]) f.value = saved[f.name]; });
            draft.addEventListener('input', debounce(() => store.set(key, Object.fromEntries(fields.map((f) => [f.name, f.value]))), 300));
        }
    }

    function initFaq() {
        const input = $('#faq-search');
        if (!input) return;
        let topic = '';
        const apply = () => {
            const q = input.value.trim().toLowerCase();
            let shown = 0;
            $$('[data-faq]').forEach((item) => {
                const ok = (!topic || item.dataset.faq === topic) && item.textContent.toLowerCase().includes(q);
                item.hidden = !ok;
                if (ok) shown += 1;
            });
            $('#faq-none').hidden = shown > 0;
        };
        input.addEventListener('input', apply);
        $$('[data-topic]').forEach((chip) => chip.addEventListener('click', () => {
            topic = chip.dataset.topic;
            $$('[data-topic]').forEach((c) => c.classList.toggle('active', c === chip));
            apply();
        }));
    }

    function initGoldTable() {
        const table = $('#gold-table');
        if (!table) return;
        const body = table.tBodies[0];
        const rows = $$('tr[data-row]', body);
        const search = $('#gold-search');
        const state = $('#gold-state');
        const apply = () => {
            const q = search.value.trim().toLowerCase();
            let shown = 0;
            rows.forEach((r) => {
                const ok = r.textContent.toLowerCase().includes(q) && (!state.value || r.dataset.state === state.value);
                r.hidden = !ok;
                if (ok) shown += 1;
            });
            $('#gold-count').textContent = shown;
            $('#gold-none').hidden = shown > 0 || !rows.length;
        };
        const initial = new URLSearchParams(location.search).get('query');
        if (initial) search.value = initial;
        search.addEventListener('input', apply);
        state.addEventListener('change', apply);
        $$('th[data-sort]', table).forEach((th) => {
            th.tabIndex = 0;
            const sort = () => {
                const index = th.cellIndex;
                const dir = th.getAttribute('aria-sort') === 'ascending' ? -1 : 1;
                $$('th[data-sort]', table).forEach((x) => x.removeAttribute('aria-sort'));
                th.setAttribute('aria-sort', dir === 1 ? 'ascending' : 'descending');
                const val = (r) => r.cells[index].dataset.value ?? r.cells[index].textContent.trim();
                rows.sort((a, b) => dir * val(a).localeCompare(val(b), 'en', { numeric: true })).forEach((r) => body.appendChild(r));
            };
            th.addEventListener('click', sort);
            th.addEventListener('keydown', (e) => { if (e.key === 'Enter') sort(); });
        });
        apply();
    }

    /* Listing page: budget sliders, sort menu, header clock */
    function initBudget() {
        const box = $('[data-budget]');
        if (!box) return;
        const min = $('[name="min_price"]', box);
        const max = $('[name="max_price"]', box);
        const low = $('[data-budget-min]', box);
        const high = $('[data-budget-max]', box);
        const top = min.options.length - 1;
        const sync = () => { low.value = min.selectedIndex; high.value = max.selectedIndex; };
        [low, high].forEach((r) => { r.min = 0; r.max = top; r.step = 1; });
        low.addEventListener('input', () => {
            if (Number(low.value) > Number(high.value)) low.value = high.value;
            min.selectedIndex = Number(low.value);
        });
        high.addEventListener('input', () => {
            if (Number(high.value) < Number(low.value)) high.value = low.value;
            max.selectedIndex = Number(high.value);
        });
        min.addEventListener('change', () => { if (min.selectedIndex > max.selectedIndex) max.selectedIndex = min.selectedIndex; sync(); });
        max.addEventListener('change', () => { if (max.selectedIndex < min.selectedIndex) min.selectedIndex = max.selectedIndex; sync(); });
        sync();
    }

    /* Radios that can be switched off by clicking them again */
    function initToggleRadios() {
        const radios = $$('input[type="radio"][data-optional]');
        const remember = () => radios.forEach((r) => { r.dataset.was = r.checked; });
        radios.forEach((radio) => radio.addEventListener('click', () => {
            if (radio.dataset.was === 'true') radio.checked = false;
            remember();
        }));
        remember();
    }

    /* Properties near me. The position stays in the browser: it is only compared
       with this table of city centres, and only the matching city name is searched. */
    const CITY_POINTS = {
        hyderabad: [17.385, 78.487], secunderabad: [17.44, 78.498], warangal: [17.969, 79.594], karimnagar: [18.439, 79.129],
        nizamabad: [18.673, 78.094], khammam: [17.247, 80.151], nalgonda: [17.058, 79.267], mahbubnagar: [16.737, 77.985],
        visakhapatnam: [17.687, 83.218], vijayawada: [16.506, 80.648], guntur: [16.307, 80.437], tirupati: [13.629, 79.419],
        nellore: [14.443, 79.987], kurnool: [15.828, 78.037], anantapur: [14.682, 77.601], kakinada: [16.989, 82.248],
        rajahmundry: [17.001, 81.804], kadapa: [14.467, 78.824], eluru: [16.711, 81.095], ongole: [15.506, 80.049],
        bengaluru: [12.972, 77.595], bangalore: [12.972, 77.595], mysuru: [12.296, 76.639], chennai: [13.083, 80.271],
        coimbatore: [11.017, 76.956], madurai: [9.925, 78.12], kochi: [9.931, 76.267], mumbai: [19.076, 72.878],
        pune: [18.52, 73.857], nagpur: [21.146, 79.088], delhi: [28.614, 77.209], 'new delhi': [28.614, 77.209],
        kolkata: [22.573, 88.364], ahmedabad: [23.023, 72.571], surat: [21.17, 72.831], jaipur: [26.912, 75.787],
        lucknow: [26.847, 80.946], bhopal: [23.26, 77.413], indore: [22.72, 75.858], patna: [25.594, 85.138],
        bhubaneswar: [20.296, 85.825], chandigarh: [30.733, 76.779]
    };

    function kilometres(a, b) {
        const rad = (d) => d * Math.PI / 180;
        const h = Math.sin(rad(b[0] - a[0]) / 2) ** 2
            + Math.cos(rad(a[0])) * Math.cos(rad(b[0])) * Math.sin(rad(b[1] - a[1]) / 2) ** 2;
        return 12742 * Math.asin(Math.sqrt(h));
    }

    function initNearMe() {
        const button = $('[data-near-me]');
        if (!button) return;
        button.addEventListener('click', () => {
            const cities = $$('#city-list option').map((o) => o.value)
                .filter((name) => CITY_POINTS[name.trim().toLowerCase()]);
            if (!navigator.geolocation) { toast('Your browser cannot share a location. Choose a city instead.', 'error'); return; }
            if (!cities.length) { toast('Choose a city instead: none of the listed cities can be located.', 'info'); return; }
            button.disabled = true;
            navigator.geolocation.getCurrentPosition((position) => {
                const here = [position.coords.latitude, position.coords.longitude];
                const nearest = cities
                    .map((name) => ({ name, km: kilometres(here, CITY_POINTS[name.trim().toLowerCase()]) }))
                    .sort((a, b) => a.km - b.km)[0];
                button.disabled = false;
                if (nearest.km > 150) { toast(`No listings nearby. The closest city with listings is ${nearest.name}, about ${Math.round(nearest.km)} km away.`, 'info'); return; }
                location.assign(cfg.exploreUrl + '?city=' + encodeURIComponent(nearest.name.trim()));
            }, () => {
                button.disabled = false;
                toast('Location was not shared. Choose a city instead.', 'info');
            }, { timeout: 10000, maximumAge: 600000 });
        });
    }

    function initListingExtras() {
        $$('[data-autosubmit]').forEach((el) => el.addEventListener('change', () => el.form.requestSubmit()));
        const clock = $('[data-clock]');
        if (!clock) return;
        const format = new Intl.DateTimeFormat('en-GB', { timeZone: 'Asia/Kolkata', day: '2-digit', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false });
        const run = () => { clock.textContent = format.format(new Date()).replace(',', ''); };
        run();
        setInterval(run, 1000);
    }

    /* Inactivity warning, signed-in users only */
    function initSession() {
        if (cfg.auth !== '1') return;
        const limit = Number(cfg.sessionSeconds) * 1000;
        const node = $('#session-modal');
        const modal = () => bootstrap.Modal.getOrCreateInstance(node);
        let lastPing = Date.now();
        store.set('lastActive', lastPing);
        async function keepAlive() {
            lastPing = Date.now();
            store.set('lastActive', lastPing);
            try { await fetch(cfg.pingUrl, { redirect: 'manual' }); } catch (e) { /* offline */ }
        }
        const activity = () => {
            if (!node.classList.contains('show') && Date.now() - lastPing > 60000) keepAlive();
        };
        ['pointerdown', 'pointermove', 'keydown', 'scroll'].forEach((n) => addEventListener(n, activity, { passive: true }));
        $('[data-stay]', node).addEventListener('click', () => { keepAlive(); modal().hide(); });
        setInterval(() => {
            const idle = Date.now() - store.get('lastActive', lastPing);
            if (idle >= limit) $('#logout-form').submit();
            else if (idle >= limit - 120000) { if (!node.classList.contains('show')) modal().show(); }
            else if (node.classList.contains('show')) modal().hide();
        }, 5000);
    }

    /* Boot */
    document.addEventListener('click', (e) => {
        const watch = e.target.closest('[data-watch]');
        if (watch) { toggleId('watch', Number(watch.dataset.watch)); return; }
        const compare = e.target.closest('[data-compare]');
        if (compare) { toggleId('compare', Number(compare.dataset.compare)); return; }
        if (e.target.closest('[data-compare-clear]')) { store.set('compare', []); paintSelections(); return; }
        if (e.target.closest('[data-theme-toggle]')) {
            const next = document.documentElement.dataset.bsTheme === 'dark' ? 'light' : 'dark';
            document.documentElement.dataset.bsTheme = next;
            store.set('theme', next);
            paintThemeButton();
            return;
        }
        const sharer = e.target.closest('[data-share]');
        if (sharer) { share(sharer); return; }
        if (e.target.closest('[data-print]')) print();
    });
    addEventListener('storage', paintSelections);

    paintThemeButton();
    hydrate();
    setInterval(tick, 1000);
    [initScroll, initReveal, initCountUp, initHeroSearch, initVoice, initPalette,
        initViewToggle, initSavedSearches, initRecent, initWatchlist, initCompare, initCalculators,
        initShareAndCalendar, initZoom, initForms, initFaq, initGoldTable, initBudget, initToggleRadios, initNearMe, initListingExtras, initSession]
        .forEach((init) => {
            try { init(); } catch (error) { console.error(init.name, error); }
        });

    $$('#server-messages [data-message]').forEach((el) => {
        const tag = el.dataset.tag;
        toast(el.dataset.message, tag.includes('error') ? 'error' : tag.includes('success') ? 'success' : 'info');
    });
})();
