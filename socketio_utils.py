# socketio.py

from flask_socketio import SocketIO
import logging
from threading import Thread

socketio = SocketIO(
    cors_allowed_origins="*",
    async_mode='threading',
    ping_timeout=5000,
    ping_interval=2500,
    # logger=True,
    # engineio_logger=True,
    max_http_buffer_size=1e8
)

# Socket.IO connection event handlers for debugging
@socketio.on('connect')
def handle_global_connect():
    logging.info("Client connected (global namespace)")

@socketio.on('disconnect')
def handle_global_disconnect():
    logging.info("Client disconnected (global namespace)")

# Market price subscription handlers



@socketio.on('subscribe_to_market_price', namespace='/account_info')
def handle_market_price_subscription(data):
    from threading import Thread
    try:
        from general.general import MARKET_PRICE_SUBSCRIBERS, MARKET_PRICE_SUBSCRIBERS_LOCK, fetch_market_price
    except ImportError:
        logging.error('Failed to import market price globals; will retry on next event')
        return
    symbol = data.get('symbol')
    if not symbol:
        return
    logging.info(f"Client subscribed to market price updates for symbol: {symbol}")
    logging.debug(f"Handling market price subscription for {symbol}")
    with MARKET_PRICE_SUBSCRIBERS_LOCK:
        count = MARKET_PRICE_SUBSCRIBERS.get(symbol, 0) + 1
        MARKET_PRICE_SUBSCRIBERS[symbol] = count
        if count == 1:
            thread = Thread(target=fetch_market_price, args=(symbol,), daemon=True)
            thread.start()
            logging.debug(f"Started market price thread for {symbol}")


@socketio.on('unsubscribe_from_market_price', namespace='/account_info')
def handle_market_price_unsubscribe(data):
    try:
        from general.general import MARKET_PRICE_SUBSCRIBERS, MARKET_PRICE_SUBSCRIBERS_LOCK
    except ImportError:
        logging.error('Failed to import market price globals; will retry on next event')
        return
    symbol = data.get('symbol')
    if not symbol:
        return
    logging.info(f"Client unsubscribed from market price updates for symbol: {symbol}")
    with MARKET_PRICE_SUBSCRIBERS_LOCK:
        count = MARKET_PRICE_SUBSCRIBERS.get(symbol, 0)
        if count > 0:
            MARKET_PRICE_SUBSCRIBERS[symbol] = count - 1