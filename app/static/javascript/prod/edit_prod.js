document.addEventListener('DOMContentLoaded', () => {
    const table = document.getElementById('table');

    table.addEventListener('click', (event) => {
        if (event.target.classList.contains('edit-btn')) {
            const row = event.target.closest('tr');
            const cells = row.querySelectorAll('td');
            cells.forEach((cell, index) => {
                if (3 < index && index < cells.length - 1) {
                    cell.setAttribute('contenteditable', 'true');
                    row.querySelector('td:nth-child(5)').focus();
                }
            });
            event.target.style.display = 'none';
            row.querySelector('.save-btn').style.display = 'inline-block';
        } else if (event.target.classList.contains('save-btn')) {
            const row = event.target.closest('tr');
            const cells = row.querySelectorAll('td');
            cells.forEach((cell, index) => {
                if (3 < index && index < cells.length - 1) {
                    cell.removeAttribute('contenteditable');
                }
            });
            const data = Array.from(cells).map(cell => cell.innerText);
            const recordId = row.getAttribute('id');

            fetch(`/edit_prod`, {
                method: 'PATCH',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    id: recordId,
                    monthly_plan: data[4],
                    daily_plan: data[5],
                    defect: data[6],
                    broken: data[7],
                    unit_weight_monthly: data[8],
                    unit_weight_norm: data[9],
                    price: data[10],
                    price_with_delivery: data[11],
                    production_norm: data[12]
                })
            })
            .then(response => {
                if (!response.ok) {
                    throw new Error('Network response was not ok ' + response.statusText);
                }
                return response.json();
            })
            .then(result => {
                if (result.success) {
                    window.showMessage(result.message, 'success');
                } else {
                    window.showMessage(result.message, 'error');
                }
            })
            .catch(error => {
                console.error('Ошибка:', error);
                window.showMessage('Произошла ошибка при отправке данных.', 'error');
            });

            event.target.style.display = 'none';
            row.querySelector('.edit-btn').style.display = 'inline-block';
        }
    });

    table.addEventListener('keydown', (event) => {
        if (event.key === 'Enter') {
            event.preventDefault();
            const activeElement = document.activeElement;
            if (activeElement.tagName === 'TD' && activeElement.hasAttribute('contenteditable')) {
                const row = activeElement.closest('tr');
                const cells = row.querySelectorAll('td[contenteditable="true"]');
                const currentCellIndex = Array.from(cells).indexOf(activeElement);
                if (currentCellIndex !== -1 && currentCellIndex < cells.length - 1) {
                    cells[currentCellIndex + 1].focus();
                }
            }
        }
    });
});
