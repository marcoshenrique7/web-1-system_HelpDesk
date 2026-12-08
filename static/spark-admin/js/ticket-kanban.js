document.addEventListener('DOMContentLoaded', () => {
    const board = document.querySelector('[data-kanban-board]');
    if (!board) return;

    const feedback = document.querySelector('[data-kanban-feedback]');
    const announcement = document.querySelector('[data-kanban-announcement]');
    let pointerDrag = null;
    let clickSuppression = null;

    const updateColumnCount = (column, difference) => {
        const count = column.querySelector('[data-column-count]');
        const nextCount = Number(count.textContent) + difference;
        count.textContent = String(nextCount);
        const emptyState = column.querySelector('[data-column-empty]');
        emptyState.hidden = nextCount !== 0;
    };

    const findColumn = (statusId) => Array.from(
        board.querySelectorAll('[data-kanban-column]')
    ).find((column) => column.dataset.kanbanColumn === String(statusId));

    const moveCard = async (card, targetStatusId) => {
        const previousStatusId = card.dataset.statusId;
        const form = card.querySelector('.kanban-status-form');
        const select = form?.querySelector('select');
        if (!form || !select || previousStatusId === String(targetStatusId)) return;

        const sourceColumn = card.closest('[data-kanban-column]');
        const targetColumn = findColumn(targetStatusId);
        if (!sourceColumn || !targetColumn) return;

        feedback.classList.add('d-none');
        // A mudança por arraste não altera o select como uma mudança manual.
        // Campos desabilitados são omitidos do FormData.
        select.value = String(targetStatusId);
        const requestBody = new URLSearchParams(new FormData(form));
        card.classList.add('is-saving');
        select.disabled = true;

        try {
            const response = await fetch(form.action, {
                method: 'POST',
                body: requestBody,
                headers: {
                    'Accept': 'application/json',
                    'X-Requested-With': 'XMLHttpRequest',
                },
            });
            const result = await response.json();
            if (!response.ok || !result.ok) {
                throw new Error(result.error || 'Não foi possível atualizar o chamado.');
            }

            targetColumn.querySelector('[data-kanban-cards]').append(card);
            card.dataset.statusId = String(result.status_id);
            select.value = String(result.status_id);
            if (sourceColumn !== targetColumn) {
                updateColumnCount(sourceColumn, -1);
                updateColumnCount(targetColumn, 1);
            }
            announcement.textContent = `Chamado movido para ${result.status_name}.`;
        } catch (error) {
            select.value = previousStatusId;
            feedback.textContent = error.message || 'Não foi possível atualizar o chamado.';
            feedback.classList.remove('d-none');
        } finally {
            card.classList.remove('is-saving');
            select.disabled = false;
        }
    };

    board.addEventListener('change', (event) => {
        if (!event.target.matches('.kanban-status-form select')) return;
        const card = event.target.closest('[data-kanban-card]');
        moveCard(card, event.target.value);
    });

    board.addEventListener('pointerdown', (event) => {
        const card = event.target.closest('[data-kanban-card][data-can-move="true"]');
        if (
            !card
            || !event.isPrimary
            || event.button !== 0
            || event.target.closest('select, button, input, textarea')
        ) return;

        pointerDrag = {
            card,
            pointerId: event.pointerId,
            startX: event.clientX,
            startY: event.clientY,
            active: false,
        };
    });

    document.addEventListener('pointermove', (event) => {
        if (!pointerDrag || event.pointerId !== pointerDrag.pointerId) return;

        if (!pointerDrag.active) {
            const distance = Math.hypot(
                event.clientX - pointerDrag.startX,
                event.clientY - pointerDrag.startY
            );
            if (distance < 6) return;
            pointerDrag.active = true;
            pointerDrag.card.setAttribute('aria-grabbed', 'true');
            pointerDrag.card.classList.add('is-pointer-dragging');
        }

        event.preventDefault();
        board.querySelectorAll('.is-drop-target').forEach((column) => {
            column.classList.remove('is-drop-target');
        });
        const targetColumn = document.elementFromPoint(event.clientX, event.clientY)
            ?.closest('[data-kanban-column]');
        if (targetColumn && targetColumn !== pointerDrag.card.closest('[data-kanban-column]')) {
            targetColumn.classList.add('is-drop-target');
        }
    });

    const finishPointerDrag = (event, shouldMove) => {
        if (!pointerDrag || event.pointerId !== pointerDrag.pointerId) return;

        const drag = pointerDrag;
        pointerDrag = null;
        drag.card.setAttribute('aria-grabbed', 'false');
        drag.card.classList.remove('is-pointer-dragging');
        board.querySelectorAll('.is-drop-target').forEach((column) => {
            column.classList.remove('is-drop-target');
        });

        if (drag.active) {
            clickSuppression = drag.card;
            setTimeout(() => {
                if (clickSuppression === drag.card) clickSuppression = null;
            }, 0);
        }
        if (!shouldMove || !drag.active) return;
        const targetColumn = document.elementFromPoint(event.clientX, event.clientY)
            ?.closest('[data-kanban-column]');
        if (targetColumn) {
            moveCard(drag.card, targetColumn.dataset.kanbanColumn);
        }
    };

    document.addEventListener('pointerup', (event) => finishPointerDrag(event, true));
    document.addEventListener('pointercancel', (event) => finishPointerDrag(event, false));
    document.addEventListener('click', (event) => {
        if (!clickSuppression) return;
        if (event.target.closest('[data-kanban-card]') === clickSuppression) {
            event.preventDefault();
            event.stopPropagation();
        }
        clickSuppression = null;
    }, true);
});
