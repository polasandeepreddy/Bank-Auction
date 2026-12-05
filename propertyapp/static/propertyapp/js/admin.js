/* Small helpers for the admin forms. */
(function () {
    'use strict';

    // Read prices back in Indian style, so a missing or extra zero is obvious.
    function describe(value) {
        const amount = Number(value);
        if (value === '' || !Number.isFinite(amount) || amount < 0) return '';
        let text = '₹ ' + amount.toLocaleString('en-IN');
        if (amount >= 1e7) text += '  =  ' + (amount / 1e7).toLocaleString('en-IN', { maximumFractionDigits: 2 }) + ' crore';
        else if (amount >= 1e5) text += '  =  ' + (amount / 1e5).toLocaleString('en-IN', { maximumFractionDigits: 2 }) + ' lakh';
        return text;
    }

    document.querySelectorAll('input[data-money]').forEach((input) => {
        const hint = document.createElement('span');
        hint.className = 'money-hint';
        hint.setAttribute('aria-live', 'polite');
        input.insertAdjacentElement('afterend', hint);
        const paint = () => { hint.textContent = describe(input.value); };
        input.addEventListener('input', paint);
        paint();
    });

    // Show the chosen photo before saving.
    document.querySelectorAll('input[type="file"][accept^="image"]').forEach((input) => {
        let preview;
        input.addEventListener('change', () => {
            if (preview) { URL.revokeObjectURL(preview.src); preview.remove(); preview = null; }
            const file = input.files[0];
            if (!file || !file.type.startsWith('image/')) return;
            preview = document.createElement('img');
            preview.className = 'photo-preview';
            preview.alt = 'Selected photo';
            preview.src = URL.createObjectURL(file);
            input.insertAdjacentElement('afterend', preview);
        });
    });

    // Offer values already in use while typing.
    document.querySelectorAll('input[data-suggest]').forEach((input) => {
        const list = document.createElement('datalist');
        list.id = input.id + '_list';
        JSON.parse(input.dataset.suggest).forEach((value) => list.appendChild(new Option(value, value)));
        input.setAttribute('list', list.id);
        input.after(list);
    });

    const byId = (id) => document.getElementById(id);

    function setValue(input, value) {
        input.value = value;
        input.dispatchEvent(new Event('input', { bubbles: true }));
        input.dispatchEvent(new Event('change', { bubbles: true }));
    }

    // One-click buttons under a box. "make" returns [input, value] pairs, or a message.
    function helpers(inputId, choices) {
        const input = byId(inputId);
        if (!input) return;
        const holder = input.closest('.fieldBox') || input.closest('.form-row');
        const bar = document.createElement('div');
        bar.className = 'quick';
        const note = document.createElement('span');
        note.setAttribute('role', 'status');
        choices.forEach(([label, make]) => {
            const button = document.createElement('button');
            button.type = 'button';
            button.textContent = label;
            button.addEventListener('click', () => {
                const result = make(input);
                if (typeof result === 'string') { note.textContent = result; return; }
                note.textContent = '';
                result.forEach(([target, value]) => setValue(target, value));
            });
            bar.appendChild(button);
        });
        bar.appendChild(note);
        holder.appendChild(bar);
    }

    function fromReserve(share) {
        return (input) => {
            const reserve = Number(byId('id_Reserve_price').value);
            return reserve > 0 ? [[input, String(Math.round(reserve * share))]] : 'Enter the reserve price first.';
        };
    }

    // Moves the auction start by some days and hours, then fills another date and time pair.
    function fromStart(prefix, days, hours, clock) {
        return () => {
            const date = /^(\d{4})-(\d{2})-(\d{2})$/.exec(byId('id_Auction_start_date_0').value.trim());
            const time = /^(\d{1,2}):(\d{2})/.exec(byId('id_Auction_start_date_1').value.trim());
            if (!date || !time) return 'Enter the auction start date and time first.';
            const at = new Date(Date.UTC(+date[1], date[2] - 1, +date[3] + days, +time[1] + hours, +time[2]));
            const iso = at.toISOString();
            return [[byId(prefix + '_0'), iso.slice(0, 10)], [byId(prefix + '_1'), clock || iso.slice(11, 19)]];
        };
    }

    if (byId('id_Reserve_price')) {
        helpers('id_Amount', [['Same as reserve price', fromReserve(1)]]);
        helpers('id_EMD_amount', [['10% of reserve price', fromReserve(0.1)]]);
        helpers('id_Bid_increment', [10000, 25000, 50000].map((value) => ['₹ ' + value.toLocaleString('en-IN'), (input) => [[input, String(value)]]]));
    }
    if (byId('id_Auction_start_date_0')) {
        helpers('id_Auction_end_date_0', [['2 hours after start', fromStart('id_Auction_end_date', 0, 2)]]);
        helpers('id_EMD_submission_date_0', [['Day before auction, 5 PM', fromStart('id_EMD_submission_date', -1, 0, '17:00:00')]]);
    }

    // The long property form, shown one step at a time.
    function wizard() {
        const steps = Array.from(document.querySelectorAll('.change-form fieldset.wizard-step'));
        if (steps.length < 2) return;
        const owner = steps[0].closest('form');
        const extras = Array.from(owner.querySelectorAll('fieldset.wizard-extra'));
        const submitRows = Array.from(owner.querySelectorAll('.submit-row'));
        const adding = location.pathname.endsWith('/add/');
        const titles = steps.map((step) => step.querySelector('h2').textContent.replace(/^\s*Step \d+:\s*/, '').trim());
        let current = Math.max(0, steps.findIndex((step) => step.querySelector('.errorlist')));
        let onePage = false;
        try { onePage = localStorage.getItem('ja:onepage') === '1'; } catch (e) { /* storage blocked */ }

        const element = (tag, className, text) => {
            const node = document.createElement(tag);
            if (className) node.className = className;
            if (text) node.textContent = text;
            return node;
        };
        const button = (className, text, action) => {
            const node = element('button', className, text);
            node.type = 'button';
            node.addEventListener('click', action);
            return node;
        };

        const head = element('div', 'wz-head');
        const chips = element('div', 'wz-steps');
        const chipList = titles.map((title, i) => {
            const chip = button('wz-chip', '', () => go(i));
            chip.append(element('b', '', String(i + 1)), element('span', '', title));
            chips.appendChild(chip);
            return chip;
        });
        const mode = button('wz-mode', '', () => {
            onePage = !onePage;
            try { localStorage.setItem('ja:onepage', onePage ? '1' : '0'); } catch (e) { /* storage blocked */ }
            paint();
        });
        head.append(chips, mode);
        steps[0].before(head);

        const foot = element('div', 'wz-foot');
        const back = button('wz-back', '← Back', () => go(current - 1));
        const warning = element('span', 'wz-warning');
        warning.setAttribute('role', 'alert');
        const next = button('wz-next', '', () => {
            const empty = missing(steps[current]);
            if (empty.length) {
                empty.forEach((input) => input.classList.add('wz-missing'));
                warning.textContent = 'Fill the boxes marked in red to continue.';
                empty[0].focus();
                return;
            }
            go(current + 1);
        });
        foot.append(back, warning, next);
        (extras[extras.length - 1] || steps[steps.length - 1]).after(foot);

        function missing(step) {
            return Array.from(step.querySelectorAll('[data-required]')).filter((input) => !input.value.trim());
        }

        function paintChips() {
            steps.forEach((step, i) => {
                const required = step.querySelector('[data-required]');
                chipList[i].classList.toggle('done', Boolean(required) && !missing(step).length);
                chipList[i].classList.toggle('error', Boolean(step.querySelector('.errorlist')));
                chipList[i].classList.toggle('active', !onePage && i === current);
            });
        }

        function paint() {
            const last = current === steps.length - 1;
            steps.forEach((step, i) => { step.hidden = !onePage && i !== current; });
            extras.forEach((set) => { set.hidden = !onePage && !last; });
            foot.hidden = onePage;
            back.hidden = current === 0;
            next.hidden = last;
            if (!last) next.textContent = 'Next: ' + titles[current + 1] + ' →';
            // While adding, Save appears at the end; while editing it is always there.
            submitRows.forEach((row) => { row.hidden = adding && !onePage && !last; });
            mode.textContent = onePage ? 'Show one step at a time' : 'Show everything on one page';
            warning.textContent = '';
            paintChips();
        }

        function go(index) {
            current = Math.min(Math.max(index, 0), steps.length - 1);
            if (onePage) steps[current].scrollIntoView({ behavior: 'smooth' });
            paint();
            if (!onePage) head.scrollIntoView({ block: 'nearest' });
        }

        function typed(event) {
            if (event.target.classList) event.target.classList.remove('wz-missing');
            paintChips();
        }
        owner.addEventListener('input', typed);
        owner.addEventListener('change', typed);
        // Bank and property type are search boxes that report changes through Django's jQuery.
        if (window.django && django.jQuery) django.jQuery(owner).on('change', 'select', paintChips);
        // Enter in a text box moves to the next step instead of saving a half filled form.
        owner.addEventListener('keydown', (event) => {
            if (event.key !== 'Enter' || onePage || !adding || current === steps.length - 1) return;
            if (event.target.tagName === 'INPUT') { event.preventDefault(); next.click(); }
        });
        paint();
    }
    wizard();

    // Warn before leaving a form with unsaved changes.
    const form = document.querySelector('.change-form #content-main form');
    if (form) {
        let changed = false;
        form.addEventListener('input', () => { changed = true; });
        form.addEventListener('submit', () => { changed = false; });
        addEventListener('beforeunload', (event) => {
            if (changed) { event.preventDefault(); event.returnValue = ''; }
        });
    }
})();
