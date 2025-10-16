document.addEventListener('DOMContentLoaded', () => {
    // Получаем все кнопки с классом add-btn
    const addButtons = document.querySelectorAll('.add-btn-pack');

    // Проходим по каждой кнопке и добавляем обработчик события
    addButtons.forEach(addButton => {
        addButton.addEventListener('click', () => {
            const id_prod = addButton.getAttribute('data-id-prod'); // Получаем id продукции
            const team = addButton.getAttribute('data-team'); // Получаем значение смены
            const oven = addButton.getAttribute('data-oven'); // Получаем значение печи
            const line = addButton.getAttribute('data-line'); // Получаем значение линии
            const code_prod = addButton.getAttribute('data-code'); // Получаем значение кода продукции

            const table = document.getElementById('table');
            // Создаем новую строку
            const newRow = document.createElement('tr');

            // Создаем ячейки для новой строки
            const cells = [team, oven, line, code_prod, '', '', '', '', '', '']; // Пустые значения для новых ячеек
            cells.forEach((cellValue, index) => {
                const cell = document.createElement('td');
                if (index > 3) {
                    cell.setAttribute('contenteditable', 'true');
                }
                cell.innerText = cellValue;
                newRow.appendChild(cell);
            });

            // Создаем ячейку с кнопками
            const actionCell = document.createElement('td');
            actionCell.classList.add('td-with-svg');
            const saveButton = document.createElement('button');
            saveButton.classList.add('btn-reset', 'svg-item', 'save-btn');
            saveButton.innerHTML = `
            <svg width="16" height="16" viewBox="0 0 16 16" fill="none" xmlns="http://www.w3.org/2000/svg">
                <path d="M11 2H9V5H11V2Z"/>
                <path d="M1.5 0H13.0858C13.4836 0 13.8651 0.158035 14.1464 0.43934L15.5607 1.85355C15.842 2.13486 16 2.51639 16 2.91421V14.5C16 15.3284 15.3284 16 14.5 16H1.5C0.671573 16 0 15.3284 0 14.5V1.5C0 0.671573 0.671573 0 1.5 0ZM1 1.5V14.5C1 14.7761 1.22386 15 1.5 15H2V10.5C2 9.67157 2.67157 9 3.5 9H12.5C13.3284 9 14 9.67157 14 10.5V15H14.5C14.7761 15 15 14.7761 15 14.5V2.91421C15 2.78161 14.9473 2.65443 14.8536 2.56066L13.4393 1.14645C13.3456 1.05268 13.2184 1 13.0858 1H13V5.5C13 6.32843 12.3284 7 11.5 7H4.5C3.67157 7 3 6.32843 3 5.5V1H1.5C1.22386 1 1 1.22386 1 1.5ZM4 5.5C4 5.77614 4.22386 6 4.5 6H11.5C11.7761 6 12 5.77614 12 5.5V1H4V5.5ZM3 15H13V10.5C13 10.2239 12.7761 10 12.5 10H3.5C3.22386 10 3 10.2239 3 10.5V15Z"/>
            </svg>
            `;
            saveButton.style.display = 'inline-block';
            actionCell.appendChild(saveButton);
            newRow.appendChild(actionCell);

            // Добавляем новую строку в таблицу
            table.querySelector('tbody').appendChild(newRow);

            // Устанавливаем фокус на пятую ячейку новой строки
            newRow.querySelector('td:nth-child(5)').focus();

            // Обработчик события 'click' для кнопки сохранения новой записи
            saveButton.addEventListener('click', () => {
                const cells = newRow.querySelectorAll('td');
                let hasEmptyCell = false;

                // Проверка на пустые ячейки
                cells.forEach((cell, index) => {
                    if (index < cells.length - 1 && cell.innerText.trim() === '') {
                        hasEmptyCell = true;
                    }
                });

                if (hasEmptyCell) {
                    window.showMessage('Заполните все ячейки перед сохранением.', 'error');
                    return;
                }

                cells.forEach((cell, index) => {
                    if (3 < index && index < cells.length - 1) {
                        cell.removeAttribute('contenteditable');
                    }
                });
                const data = Array.from(cells).map(cell => cell.innerText);

                // Отправка данных через AJAX
                fetch('/append_pack', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json'
                    },
                    body: JSON.stringify({
                        id_prod_out: id_prod,
                        packed_prod: data[4],
                        pallet_rows: data[5],
                        row_count: data[6],
                        pallet_count: data[7],
                        tray_type: data[8],
                        tray_count: data[9]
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
                        // Обновляем строку с новыми данными
                        cells.forEach((cell, index) => {
                            if (index < cells.length - 1) {
                                cell.innerText = data[index];
                            }
                        });
                    } else {
                        window.showMessage(result.message, 'error');
                    }
                })
                .catch(error => {
                    console.error('Ошибка:', error);
                    window.showMessage('Произошла ошибка при отправке данных.', 'error');
                });

                saveButton.style.display = 'none';
            });
        });
    });
});
