document.addEventListener('DOMContentLoaded', () => {
    const table = document.getElementById('table');

    table.addEventListener('click', (event) => {
        if (event.target.classList.contains('edit-btn')) {
            const row = event.target.closest('tr');
            const cells = row.querySelectorAll('td');
            cells.forEach((cell, index) => {
                if (index > 2 && index < cells.length - 1) {
                    if (index === 4) {
                        const input = document.createElement('input');
                        input.type = 'password';
                        input.value = cell.innerText;
                        cell.appendChild(input);
                    } else {
                        cell.setAttribute('contenteditable', 'true');
                    }
                    row.querySelector('td:nth-child(4)').focus();

                }
            });
            event.target.style.display = 'none';
            row.querySelector('.save-btn').style.display = 'inline-block';
        } else if (event.target.classList.contains('save-btn')) {
            const row = event.target.closest('tr');
            const cells = row.querySelectorAll('td');
            cells.forEach((cell, index) => {
                if (index > 2 && index < cells.length - 1) {
                    if (index === 4) {
                        passwordValue = cell.querySelector('input').value;
                        cell.removeAttribute('contenteditable');
                        cell.innerText = passwordValue;
                    } else {
                        cell.removeAttribute('contenteditable');
                    }
                }
            });
            const data = Array.from(cells).map(cell => cell.innerText);
            const recordId = row.getAttribute('id');

            fetch(`/edit_user`, {
                method: 'PATCH',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    id: recordId,
                    name: data[3],
                    password: data[4]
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
            if ((activeElement.tagName === 'TD' && activeElement.hasAttribute('contenteditable')) ||
                (activeElement.tagName === 'INPUT' && activeElement.type === 'password')) {
                const row = activeElement.closest('tr');
                const cells = row.querySelectorAll('td[contenteditable="true"], td input[type="password"]');
                const currentCellIndex = Array.from(cells).indexOf(activeElement);
                if (currentCellIndex !== -1 && currentCellIndex < cells.length - 1) {
                    cells[currentCellIndex + 1].focus();
                }
            }
        }
    });
});
