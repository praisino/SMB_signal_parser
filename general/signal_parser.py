import json
import re
import MetaTrader5 as mt5
import difflib

# Canonical aliases for common indices and metals
CANONICAL_ALIASES = {
    "XAUUSD": ["XAUUSD", "GOLD", "XAU", "GOLDUSD"],
    "XAGUSD": ["XAGUSD", "SILVER", "XAG", "SILVERUSD"],
    "US30": ["US30", "DJI", "DOW", "DOWJONES", "DOW JONES", "DJIA"],
    "NAS100": ["NAS100", "NASDAQ", "NASDAQ100", "NAS"],
    "SPX500": ["SPX500", "S&P500", "SP500", "S&P", "SPX"],
    # Add more as needed
}


def clean_signals(signal):
    # Regular expression to match emojis
    emoji_pattern = re.compile(
        "["
        "\U0001F600-\U0001F64F"  # emoticons
        "\U0001F300-\U0001F5FF"  # symbols & pictographs
        "\U0001F680-\U0001F6FF"  # transport & map symbols
        "\U0001F1E0-\U0001F1FF"  # flags (iOS)
        "\U00002702-\U000027B0"  # Dingbats
        "\U000024C2-\U0001F251"
        "]+", flags=re.UNICODE
    )

    # Regular expression to match TP or SL followed by a space, digit, and space
    tp_sl_pattern = re.compile(r"(TP|SL)\s+(\d+)\s", flags=re.IGNORECASE)

    # Remove newlines
    signal = signal.replace('\n', ' ')
    # Remove emojis
    signal = emoji_pattern.sub(r'', signal)
    # Remove all symbols except alphanumeric characters, spaces, and '.'
    signal = re.sub(r"[^a-zA-Z0-9\s.]", "", signal)
    # Capitalize signal
    signal = signal.upper()
    # Convert "STOP LOSS" to SL
    signal = signal.replace("STOP LOSS", "SL")
    # Merge TP or SL with numbers
    signal = tp_sl_pattern.sub(r"\1\2 ", signal)
    # Convert all " :" with ":"
    signal = signal.replace(":", "")
    # Convert all "TP1 ", "TP2 ", or anything with "TPx " to "TP " using re
    signal = re.sub(r"TP[1-9] ", "TP ", signal)
    # Replace double spaces with a single space
    signal = signal.replace("  ", " ")
    # Convert all "TP " to "TP" and "SL " to "SL"
    signal = signal.replace("TP ", "TP").replace("SL ", "SL")
    # Convert all text with "stop loss" regardless of capitalization to "SL"
    signal = signal.lower().replace("stop loss", "SL")
    # Convert all text with "take profit" regardless of capitalization to "TP"
    signal = signal.lower().replace("take profit", "TP")

    return signal


def get_broker_symbol_map():
    """Builds a mapping from canonical base names to actual broker symbols."""
    if not mt5.initialize():
        raise RuntimeError("MT5 Initialization failed.")
    symbols = mt5.symbols_get()
    mt5.shutdown()
    broker_map = {}
    for s in symbols:
        name = s.name.upper()
        # Remove common suffixes
        base = re.sub(r'(m|pro|micro|std|cent|_.*)$', '', name, flags=re.IGNORECASE)
        for canonical, aliases in CANONICAL_ALIASES.items():
            if base in aliases or name in aliases:
                broker_map.setdefault(canonical, []).append(name)
        # Also index by base for fallback
        broker_map.setdefault(base, []).append(name)
    return broker_map


def find_best_symbol(user_input, broker_map):
    """Find the best broker symbol for a user input."""
    user_input = user_input.upper().replace(" ", "")
    # Try direct match
    for canonical, aliases in CANONICAL_ALIASES.items():
        if user_input in aliases:
            if canonical in broker_map:
                return broker_map[canonical][0]
    # Try base match
    base = re.sub(r'(m|pro|micro|std|cent|_.*)$', '', user_input, flags=re.IGNORECASE)
    if base in broker_map:
        return broker_map[base][0]
    # Fuzzy match
    all_symbols = [s for v in broker_map.values() for s in v]
    matches = difflib.get_close_matches(user_input, all_symbols, n=1, cutoff=0.7)
    if matches:
        return matches[0]
    return None


# Usage in your signal parser:
def parse_signal_with_llm(cleaned_signal):
    # Define known instruments and their mappings
    instrument_mapping = {
        "Gold": "XAUUSD",
        "XAUUSD": "XAUUSD",
        "Silver": "XAGUSD",
        "XAGUSD": "XAGUSD",
        "USDJPY": "USDJPY",
        "GBPJPY": "GBPJPY",
        "EURUSD": "EURUSD",
        "EURJPY": "EURJPY",
        "EURGBP": "EURGBP",
        "USDCHF": "USDCHF",
        "USDGBP": "USDGBP",
        "USDCAD": "USDCAD",
        "EURCHF": "EURCHF",
        "EURCAD": "EURCAD",
        "GBPUSD": "GBPUSD",
        "GBPCAD": "GBPCAD",
        "GBPCHF": "GBPCHF",
        "USDNOK": "USDNOK",
        "USDSEK": "USDSEK",
        "EURNOK": "EURNOK",
        "BTC": "BTCUSD",
        "BTCUSD": "BTCUSD",
        "ETHUSD": "ETHUSD",
    }

    data = {
        "instrument": None,
        "order_type": None,
        "entry_price": [],
        "stop_loss": None,
        "take_profits": []
    }

    # Extract order type (BUY/SELL)
    order_match = re.search(r'\b(BUY|SELL)\b', cleaned_signal, re.IGNORECASE)
    if order_match:
        data["order_type"] = order_match.group(1).upper()
        cleaned_signal = re.sub(r'\b(BUY|SELL)\b', '', cleaned_signal, flags=re.IGNORECASE)

    # Identify instrument
    for key, value in instrument_mapping.items():
        if key.lower() in cleaned_signal.lower():
            data["instrument"] = value
            cleaned_signal = re.sub(r'\b' + key + r'\b', '', cleaned_signal, flags=re.IGNORECASE)
            break

    # Extract entry prices (before SL or TP)
    entry_prices = re.findall(r'\d+', cleaned_signal.split('sl')[0].split('tp')[0])
    print(entry_prices)
    if entry_prices:
        entries = list(map(float, entry_prices))
        if len(entries) > 1:
            if data["order_type"] == "BUY":
                data["entry_price"] = max(entries[:2])
            elif data["order_type"] == "SELL":
                data["entry_price"] = min(entries[:2])
        else:
            data["entry_price"] = entries[0]
    print(data["entry_price"])

    # Extract stop loss (SL)
    sl_match = re.search(r'SL\d+\.?\d*', cleaned_signal, re.IGNORECASE)
    if sl_match:
        sl_price = re.search(r'\d+\.?\d*', sl_match.group(0))
        if sl_price:
            data["stop_loss"] = float(sl_price.group(0))

    # Extract take profits (TP)
    tp_matches = re.findall(r'TP\d+\.?\d*', cleaned_signal, re.IGNORECASE)
    for tp in tp_matches:
        tp_price = re.search(r'\d+\.?\d*', tp)
        if tp_price:
            data["take_profits"].append(float(tp_price.group(0)))

    # Remove duplicate take profits
    data["take_profits"] = list(dict.fromkeys(data["take_profits"]))

    # Update data['order_type'] based on mt5.symbol_info_tick(symbol)
    symbol = data['instrument']

    mt5.initialize()
    tick = mt5.symbol_info_tick(symbol)
    if not tick:
        raise ValueError(f"Unable to retrieve market price for {symbol}.")
    market_price = tick.ask
    

    # Adjust order type for pending orders
    if data['entry_price'] > market_price + (market_price * 0.00001):
        data['order_type'] = "BUY_STOP" if data['order_type'].startswith("BUY") else "SELL_LIMIT"
    elif data['entry_price'] < market_price - (market_price * 0.00001):
        data['order_type'] = "BUY_LIMIT" if data['order_type'].startswith("BUY") else "SELL_STOP"

    broker_map = get_broker_symbol_map()
    user_symbol = data['instrument']  # e.g., "XAUUSDM", "DOW JONES"
    actual_symbol = find_best_symbol(user_symbol, broker_map)
    if not actual_symbol:
        raise ValueError(f"Could not find a matching symbol for {user_symbol}")
    data['instrument'] = actual_symbol

    return data
