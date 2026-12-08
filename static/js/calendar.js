(() => {
    const dialog = document.getElementById('event-dialog');
    if (!dialog) return;
    const form = dialog.querySelector('form');
    const error = document.getElementById('event-error');
    document.querySelector('[data-open-event]').addEventListener('click', () => dialog.showModal());
    dialog.querySelector('[data-close-event]').addEventListener('click', () => dialog.close());
    form.addEventListener('submit', async event => {
        event.preventDefault();
        const submit = form.querySelector('[type=submit]');
        if (submit.disabled) return;
        const data = new FormData(form);
        const payload = Object.fromEntries(data);
        delete payload.csrfmiddlewaretoken;
        payload.reminders = data.getAll('reminders');
        payload.type = 'reminder';
        payload.recurring = payload.recurrence !== 'none';
        submit.disabled = true;
        error.textContent = '';
        try {
            const response = await fetch(form.action, {
                method: 'POST',
                headers: {'Content-Type': 'application/json', 'X-CSRFToken': data.get('csrfmiddlewaretoken')},
                body: JSON.stringify(payload),
            });
            if (response.status === 403) throw new Error('Etkinlik ekleme yetkisini ve oturumunuzu kontrol edin.');
            const result = await response.json();
            if (!response.ok || !result.success) throw new Error(result.error || 'Etkinlik kaydedilemedi.');
            location.search = new URLSearchParams({view: 'day', date: result.event.date});
        } catch (failure) {
            error.textContent = failure instanceof SyntaxError || failure instanceof TypeError
                ? 'Kayıt sonucu alınamadı. Tekrar denemeden önce takvimi kontrol edin.' : failure.message;
            submit.disabled = false;
        }
    });
})();
