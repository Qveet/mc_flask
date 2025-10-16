document.addEventListener('DOMContentLoaded', function() {
    document.getElementById('weld').addEventListener('change', function() {
        var burnCoefficientContainer = document.getElementById('burn-rate');
        if (this.checked) {
            burnCoefficientContainer.style.display = 'flex';
        } else {
            burnCoefficientContainer.style.display = 'none';
        }
    });
});