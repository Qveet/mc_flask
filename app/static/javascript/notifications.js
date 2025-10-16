document.addEventListener('DOMContentLoaded', () => {
    const messageContainer = document.createElement('div');
    messageContainer.id = 'message-container';
    messageContainer.style.position = 'fixed';
    messageContainer.style.top = '5%';
    messageContainer.style.left = '50%';
    messageContainer.style.transform = 'translate(-50%, -50%)';
    messageContainer.style.backgroundColor = 'white';
    messageContainer.style.border = '2px solid #1c1c1c';
    messageContainer.style.borderRadius = '15px';
    messageContainer.style.padding = '0 5px';
    messageContainer.style.boxShadow = '0 0 10px rgba(0, 0, 0, 0.1)';
    messageContainer.style.zIndex = '1000';
    messageContainer.style.display = 'none';
    document.body.appendChild(messageContainer);

    function showMessage(message, type) {
        messageContainer.innerHTML = `<p style="color: ${type === 'success' ? 'green' : 'red'}">${message}</p>`;
        messageContainer.style.display = 'block';
        setTimeout(() => {
            messageContainer.style.display = 'none';
        }, 2000);
    }

    window.showMessage = showMessage;
});
