// Trade confirmation modal handling
function showTradeConfirmation() {
    const modal = document.getElementById('trade-confirm-modal');
    const modalContent = document.getElementById('trade-confirmation-content');
    
    // Gather form data
    const symbol = document.getElementById('symbol').value;
    const orderType = document.getElementById('order_type').value;
    const lotSize = document.getElementById('lot_size').value;
    const entryPrice = document.getElementById('entry_price').value;
    const stopLoss = document.getElementById('stop_loss').value;
    const numberOfTrades = document.getElementById('number_of_trades').value;
    const slManagement = document.getElementById('sl_management').value;
    
    // Gather take profits
    const takeProfits = Array.from(document.getElementsByName('take_profits[]'))
        .map(input => input.value)
        .filter(tp => tp !== '');

    // Create confirmation content
    const content = `
        <h3>Confirm Trade Details</h3>
        <div class="confirmation-details">
            <p><strong>Symbol:</strong> ${symbol}</p>
            <p><strong>Order Type:</strong> ${orderType}</p>
            <p><strong>Lot Size:</strong> ${lotSize}</p>
            <p><strong>Entry Price:</strong> ${entryPrice}</p>
            <p><strong>Stop Loss:</strong> ${stopLoss}</p>
            <p><strong>Take Profits:</strong> ${takeProfits.join(', ')}</p>
            <p><strong>Number of Trades:</strong> ${numberOfTrades}</p>
            <p><strong>SL Management:</strong> ${slManagement}</p>
        </div>
    `;
    
    modalContent.innerHTML = content;
    modal.style.display = 'block';
}

function closeTradeConfirmation() {
    const modal = document.getElementById('trade-confirm-modal');
    modal.style.display = 'none';
}

function confirmAndSubmitTrade() {
    closeTradeConfirmation();
    document.getElementById('signal-form').submit();
}

// When the user clicks anywhere outside of the modal, close it
window.onclick = function(event) {
    const modal = document.getElementById('trade-confirm-modal');
    if (event.target == modal) {
        closeTradeConfirmation();
    }
}
