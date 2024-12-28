import MetaTrader5 as mt5
import logging

def initialize_mt5():
    if not mt5.initialize():
        logging.error(f"MT5 Initialization failed: {mt5.last_error()}")
        raise RuntimeError("MT5 Initialization failed.")

def get_account_info():
    initialize_mt5()
    account_info = mt5.account_info()._asdict() if mt5.account_info() else {}
    mt5.shutdown()
    return account_info

def get_trades():
    initialize_mt5()
    trades = mt5.positions_get()
    mt5.shutdown()
    return [trade._asdict() for trade in trades] if trades else []

def place_trade(symbol, order_type, lot_size, stop_loss, tp):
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
        print("Filling Modes:", filling_modes, "mt5.ORDER_FILLING_FOK:", mt5.ORDER_FILLING_FOK)
        if mt5.ORDER_FILLING_FOK in filling_modes:
            filling_mode = mt5.ORDER_FILLING_FOK
        elif mt5.ORDER_FILLING_IOC in filling_modes:
            filling_mode = mt5.ORDER_FILLING_IOC
        else:
            raise ValueError("Unsupported filling mode for this symbol.")

        # Create trade request
        trade_request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": symbol,
            "volume": lot_size,
            "type": mt5_order_types[order_type],
            "price": mt5.symbol_info_tick(symbol).ask if order_type == "BUY" else mt5.symbol_info_tick(symbol).bid,
            "sl": stop_loss,
            "tp": tp,
            "deviation": 10,
            "magic": 234000,
            "comment": "Trade from Signal Parser",
            "type_filling": filling_mode,
        }

        print("Trade Request:", trade_request)
        logging.debug(f"Placing trade with params - Symbol: {symbol}, Order Type: {order_type}, Lot Size: {lot_size}, Stop Loss: {stop_loss}, Take Profit: {tp}")


        # Send the trade request
        result = mt5.order_send(trade_request)
        if result.retcode != mt5.TRADE_RETCODE_DONE:
            raise ValueError(f"Trade failed: {result.comment}")
        print(f"Trade successful: {result}")
    finally:
        mt5.shutdown()
