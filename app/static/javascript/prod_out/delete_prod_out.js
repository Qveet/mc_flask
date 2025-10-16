document.addEventListener('DOMContentLoaded', () => {
    const table = document.getElementById('table');

    table.addEventListener('click', (event) => {
        if (event.target.classList.contains('delete-btn')) {
            const row = event.target.closest('tr');
            const recordId = row.getAttribute('id');

            fetch(`/del_prod_out`, {
                method: 'DELETE',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({ id: recordId })
            })
            .then(response => {
                if (!response.ok) {
                    throw new Error('Network response was not ok ' + response.statusText);
                }
                return response.json();
            })
            .then(result => {
                if (result.success) {
                    row.remove();
                    window.showMessage(result.message, 'success');
                } else {
                    window.showMessage(result.message, 'error');
                }
            })
            .catch(error => {
                console.error('Ошибка:', error);
                window.showMessage('Произошла ошибка при удалении записи.', 'error');
            });
        }
    });
});