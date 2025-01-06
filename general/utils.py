import MetaTrader5 as mt5
import logging

def initialize_mt5():
    if not mt5.initialize():
        logging.error(f"MT5 Initialization failed: {mt5.last_error()}")
        raise RuntimeError("MT5 Initialization failed.")

def get_account_details():
    initialize_mt5()
    account_details = mt5.account_info()._asdict() if mt5.account_info() else {}
    mt5.shutdown()
    return account_details

def fetch_open_trades():
    """
    Fetch open trades for the currently logged-in account.
    """
    initialize_mt5()
    trades = mt5.positions_get()
    if trades is None:
        raise Exception("Failed to fetch open trades.")
    
    open_trades = []
    for trade in trades:
        open_trades.append({
            "symbol": trade.symbol,
            "volume": trade.volume,
            "profit": trade.profit,
            "current_price": trade.price_current,
            "stop_loss": trade.sl,
            "take_profit": trade.tp,
        })
    return open_trades

def fetch_pending_orders():
    """
    Fetch pending orders for the currently logged-in account.
    """
    initialize_mt5()
    orders = mt5.orders_get()
    if orders is None:
        raise Exception("Failed to fetch pending orders.")
    
    pending_orders = []
    for order in orders:
        pending_orders.append({
            "symbol": order.symbol,
            "entry_price": order.price_open,
            "stop_loss": order.sl,
            "take_profit": order.tp,
            "market_entry_price": order.price_current,
            "market_entry_difference": abs(round(order.price_current - order.price_open, 2))
        })
    return pending_orders

def place_trade(symbol, order_type, lot_size, stop_loss, tp, entry_price=None):
    """
    Places a trade order in MetaTrader 5.
    :param symbol: Trading symbol (e.g., "XAUUSD").
    :param order_type: Type of order (e.g., "BUY", "SELL", "BUY_LIMIT").
    :param lot_size: Size of the trade (e.g., 0.01).
    :param stop_loss: Stop-loss price.
    :param tp: Take-profit price.
    :param entry_price: Entry price for pending orders (optional).
    """
    initialize_mt5()
    try:
        # Map order_type string to MetaTrader5 constants
        mt5_order_types = {
            "BUY": mt5.ORDER_TYPE_BUY,
            "SELL": mt5.ORDER_TYPE_SELL,
            "BUY_LIMIT": mt5.ORDER_TYPE_BUY_LIMIT,
            "SELL_LIMIT": mt5.ORDER_TYPE_SELL_LIMIT,
            "BUY_STOP": mt5.ORDER_TYPE_BUY_STOP,
            "SELL_STOP": mt5.ORDER_TYPE_SELL_STOP,
        }

        if order_type not in mt5_order_types:
            raise ValueError(f"Invalid order type: {order_type}")

        # Ensure the symbol supports trading
        symbol_info = mt5.symbol_info(symbol)
        if not symbol_info or not symbol_info.visible:
            if not mt5.symbol_select(symbol, True):
                raise ValueError(f"Symbol {symbol} is not available or cannot be activated.")

        # Ensure the filling mode is supported
        filling_modes = symbol_info.filling_mode
        if mt5.ORDER_FILLING_FOK & filling_modes:
            filling_mode = mt5.ORDER_FILLING_FOK
        elif mt5.ORDER_FILLING_IOC & filling_modes:
            filling_mode = mt5.ORDER_FILLING_IOC
        elif filling_modes & mt5.ORDER_FILLING_RETURN:
            filling_mode = mt5.ORDER_FILLING_RETURN
        else:
            raise ValueError("Unsupported filling mode for this symbol.")

        # Validate market prices
        tick = mt5.symbol_info_tick(symbol)
        if not tick:
            raise ValueError(f"Unable to retrieve market price for {symbol}.")
        current_ask = tick.ask
        current_bid = tick.bid

        # Determine action based on order type
        action = mt5.TRADE_ACTION_DEAL if order_type in ["BUY", "SELL"] else mt5.TRADE_ACTION_PENDING

        # Adjust price for pending orders
        if action == mt5.TRADE_ACTION_PENDING:
            if not entry_price:
                raise ValueError("Entry price is required for pending orders.")

            if order_type in ["BUY_LIMIT", "SELL_LIMIT"]:
                if order_type == "BUY_LIMIT" and entry_price >= current_ask:
                    raise ValueError(f"Invalid entry price for BUY_LIMIT. Entry price ({entry_price}) must be less than the current Ask ({current_ask}).")
                if order_type == "SELL_LIMIT" and entry_price <= current_bid:
                    raise ValueError(f"Invalid entry price for SELL_LIMIT. Entry price ({entry_price}) must be greater than the current Bid ({current_bid}).")

            if order_type in ["BUY_STOP", "SELL_STOP"]:
                if order_type == "BUY_STOP" and entry_price <= current_ask:
                    raise ValueError(f"Invalid entry price for BUY_STOP. Entry price ({entry_price}) must be greater than the current Ask ({current_ask}).")
                if order_type == "SELL_STOP" and entry_price >= current_bid:
                    raise ValueError(f"Invalid entry price for SELL_STOP. Entry price ({entry_price}) must be less than the current Bid ({current_bid}).")

            price = entry_price
        else:
            price = current_ask if order_type == "BUY" else current_bid

        # Create trade request
        trade_request = {
            "action": action,
            "symbol": symbol,
            "volume": lot_size,
            "type": mt5_order_types[order_type],
            "price": price,
            "sl": stop_loss,
            "tp": tp,
            "deviation": 10,
            "magic": 234000,
            "comment": "Trade from Signal Parser",
            "type_filling": filling_mode,
        }

        logging.debug(f"Trade Request: {trade_request}")
        print("Trade Request:", trade_request)

        # Send the trade request
        result = mt5.order_send(trade_request)

        # Log detailed result
        if result.retcode != mt5.TRADE_RETCODE_DONE:
            raise ValueError(f"Trade failed: {result.comment}")
        print(f"Trade successful: {result}")
    finally:
        mt5.shutdown()

