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
