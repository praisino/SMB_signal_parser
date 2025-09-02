import json
import re
import MetaTrader5 as mt5
import difflib

# Canonical aliases for common indices and metals
CANONICAL_ALIASES = {
    # Metals
    "XAUUSD": [
        "XAUUSD", "GOLD", "XAU", "GOLDUSD", "XAUUSDM", "GOLD.M", "GOLDmicro", "GOLDpro", "GOLD-USD", "XAUM", "XAUUSDm"
    ],
    "XAGUSD": [
        "XAGUSD", "SILVER", "XAG", "SILVERUSD", "XAGUSDM", "SILVER.M", "SILVERmicro", "SILVERpro", "SILVER-USD", "XAGM", "XAGUSDm"
    ],

    # Major Forex Pairs
    "EURUSD": [
        "EURUSD", "EURUSDM", "EURUSDm", "EUR/USD", "EURUSDpro", "EURUSDmicro", "EURUSD.std", "EURUSD-cent"
    ],
    "GBPUSD": [
        "GBPUSD", "GBPUSDM", "GBPUSDm", "GBP/USD", "GBPUSDpro", "GBPUSDmicro", "GBPUSD.std", "GBPUSD-cent"
    ],
    "USDJPY": [
        "USDJPY", "USDJPYM", "USDJPYm", "USD/JPY", "USDJPYpro", "USDJPYmicro", "USDJPY.std", "USDJPY-cent"
    ],
    "AUDUSD": [
        "AUDUSD", "AUDUSDM", "AUDUSDm", "AUD/USD", "AUDUSDpro", "AUDUSDmicro", "AUDUSD.std", "AUDUSD-cent"
    ],
    "USDCHF": [
        "USDCHF", "USDCHFM", "USDCHFm", "USD/CHF", "USDCHFpro", "USDCHFmicro", "USDCHF.std", "USDCHF-cent"
    ],
    "USDCAD": [
        "USDCAD", "USDCADM", "USDCADm", "USD/CAD", "USDCADpro", "USDCADmicro", "USDCAD.std", "USDCAD-cent"
    ],
    "NZDUSD": [
        "NZDUSD", "NZDUSDM", "NZDUSDm", "NZD/USD", "NZDUSDpro", "NZDUSDmicro", "NZDUSD.std", "NZDUSD-cent"
    ],

    # Crosses
    "EURJPY": [
        "EURJPY", "EURJPYM", "EURJPYm", "EUR/JPY", "EURJPYpro", "EURJPYmicro", "EURJPY.std", "EURJPY-cent"
    ],
    "GBPJPY": [
        "GBPJPY", "GBPJPYM", "GBPJPYm", "GBP/JPY", "GBPJPYpro", "GBPJPYmicro", "GBPJPY.std", "GBPJPY-cent"
    ],
    "EURGBP": [
        "EURGBP", "EURGBPM", "EURGBPm", "EUR/GBP", "EURGBPpro", "EURGBPmicro", "EURGBP.std", "EURGBP-cent"
    ],

    # Indices (US)
    "US30": [
        "US30", "DJI", "DOW", "DOWJONES", "DOW JONES", "DJIA", "US30M", "US30cash", "US30Index", "US30_x10", "WS30", "DOWUSD", "DJIUSD"
    ],
    "NAS100": [
        "NAS100", "NASDAQ", "NASDAQ100", "NAS", "NAS100M", "NAS100cash", "NAS100Index", "USTEC", "USTECM", "NASUSD", "NAS100USD"
    ],
    "SPX500": [
        "SPX500", "S&P500", "SP500", "S&P", "SPX", "SPX500M", "SPX500cash", "SPX500Index", "US500", "US500M", "SPXUSD", "SP500USD"
    ],

    # Indices (Europe/Asia)
    "DE30": [
        "DE30", "GER30", "DAX", "DAX30", "DE30M", "DE30cash", "DE30Index", "GER30M", "DAXM", "DAXEUR"
    ],
    "UK100": [
        "UK100", "FTSE100", "FTSE", "UK100M", "UK100cash", "UK100Index", "FTSEGBP"
    ],
    "FR40": [
        "FR40", "CAC40", "FRA40", "FR40M", "FR40cash", "FR40Index", "CACM", "CACEUR"
    ],
    "JP225": [
        "JP225", "NIKKEI", "NIKKEI225", "JP225M", "JP225cash", "JP225Index", "N225", "N225JPY"
    ],
    "HK50": [
        "HK50", "HANGSENG", "HSI", "HK50M", "HK50cash", "HK50Index", "HSIHKD"
    ],

    # Commodities
    "WTI": [
        "WTI", "USOIL", "OIL", "OIL.WTI", "WTICrude", "USOILM", "WTIUSD"
    ],
    "BRENT": [
        "BRENT", "UKOIL", "OIL.BRENT", "BRENTCrude", "UKOILM", "BRENTUSD"
    ],

    # Crypto
    "BTCUSD": [
        "BTCUSD", "BTCUSDM", "BTC", "XBTUSD", "BTC-USD", "BTCUSDm", "BTCUSD.pro", "BTCUSDmicro", "BTC.std"
    ],
    "ETHUSD": [
        "ETHUSD", "ETHUSDM", "ETH", "ETH-USD", "ETHUSDm", "ETHUSD.pro", "ETHUSDmicro"
    ],
    "XRPUSD": [
        "XRPUSD", "XRPUSDM", "XRP", "XRP-USD", "XRPUSDm"
    ],
    "LTCUSD": [
        "LTCUSD", "LTCUSDM", "LTC", "LTC-USD", "LTCUSDm"
    ],

    # Add more as needed for your broker's offerings...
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
    # convert all "|" to "L":
    signal = signal.replace("|", "L")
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
    # convert all text with "si" to "SL"
    signal = signal.lower().replace("si", "SL")
    # Convert all text with "take profit" regardless of capitalization to "TP"
    signal = signal.lower().replace("take profit", "TP")

    print(f"Cleaned Signal: {signal}")

    return signal


def get_broker_symbol_map():
    """Builds a mapping from canonical base names to actual broker symbols."""
    if not mt5.initialize():
        raise RuntimeError("MT5 Initialization failed.")
    symbols = mt5.symbols_get()
    if not symbols:
        raise RuntimeError("Failed to get symbols from MT5")
        
    # Debug: Print available symbols
    # print("Available symbols:")
    # for s in symbols:
    #     print(f"Symbol: {s.name}")
    
    broker_map = {}
    for s in symbols:
        name = s.name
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
    if not user_input:
        return None
    user_input = user_input.upper().replace(" ", "")
    # Try direct match to canonical aliases
    for canonical, aliases in CANONICAL_ALIASES.items():
        if user_input in [a.upper().replace(" ", "") for a in aliases]:
            if canonical in broker_map:
                return broker_map[canonical][0]
    # Try base match
    base = re.sub(r'(m|pro|micro|std|cent|_.*)$', '', user_input, flags=re.IGNORECASE).upper()
    for key in broker_map:
        if base == key.upper():
            return broker_map[key][0]
    # Fuzzy match
    all_symbols = [s for v in broker_map.values() for s in v]
    matches = difflib.get_close_matches(user_input, all_symbols, n=1, cutoff=0.7)
    if matches:
        return matches[0]
    return None

# Usage in your signal parser:
def parse_signal_with_llm(cleaned_signal, user=None, broker_map=None, test_mode=False, test_prices=None):
    """Parse a cleaned signal and return structured trade data.

    Arguments:
    - cleaned_signal: preprocessed signal text (string)
    - user: optional User model instance for tracking stats
    - broker_map: optional dict mapping canonical names to broker symbols (for tests)
    - test_mode: if True, avoid calling MT5 and use test_prices for market data
    - test_prices: optional dict of market prices keyed by broker symbol when test_mode=True
    """
    # Initialize/cleanup MT5 only when not in test mode
    if not test_mode:
        mt5.shutdown()  # Ensure clean state
        if not mt5.initialize():
            raise RuntimeError("MT5 initialization failed")

    data = {
        "instrument": None,
        "order_type": None,
        "entry_price": None,
        "stop_loss": None,
        "take_profits": [],
        "market_price": None,
        "order_type_suggestion": None,
        "warning": None
    }

    # Extract order type (BUY, SELL, BUY_LIMIT, SELL_LIMIT, BUY_STOP, SELL_STOP)
    order_type_patterns = [
        r'\bBUY\s*LIMIT\b', r'\bSELL\s*LIMIT\b',
        r'\bBUY\s*STOP\b', r'\bSELL\s*STOP\b',
        r'\bBUY[_-]LIMIT\b', r'\bSELL[_-]LIMIT\b',
        r'\bBUY[_-]STOP\b', r'\bSELL[_-]STOP\b',
        r'\bBUY[_-]STOP[_-]LIMIT\b', r'\bSELL[_-]STOP[_-]LIMIT\b',
        r'\bBUY\s*STOP\s*LIMIT\b', r'\bSELL\s*STOP\s*LIMIT\b',
        r'\bBUY\b', r'\bSELL\b'
    ]
    order_type = None
    for pat in order_type_patterns:
        m = re.search(pat, cleaned_signal, re.IGNORECASE)
        if m:
            order_type = m.group(0).replace(' ', '_').replace('-', '_').upper()
            cleaned_signal = cleaned_signal.replace(m.group(0), '')
            break
    if order_type:
        data["order_type"] = order_type
    else:
        # fallback: try to find BUY or SELL
        order_match = re.search(r'\b(BUY|SELL)\b', cleaned_signal, re.IGNORECASE)
        if order_match:
            data["order_type"] = order_match.group(1).upper()
            cleaned_signal = re.sub(r'\b(BUY|SELL)\b', '', cleaned_signal, flags=re.IGNORECASE)

    # Identify instrument
    if broker_map is None:
        broker_map = get_broker_symbol_map()

    # Find all alias occurrences with positions so we can pick the alias
    # closest to the order word (BUY/SELL). This avoids matching provider
    # names like "James Gold Master" when the real symbol appears later.
    signal_upper = cleaned_signal.upper()
    alias_matches = []  # list of (index, canonical, alias)
    for canonical, aliases in CANONICAL_ALIASES.items():
        for alias in aliases:
            idx = signal_upper.find(alias.upper())
            if idx != -1:
                alias_matches.append((idx, canonical, alias))

    user_symbol = None
    if alias_matches:
        # find order word position
        order_m = re.search(r"\b(BUY|SELL)\b", cleaned_signal, re.IGNORECASE)
        order_pos = order_m.start() if order_m else None
        if order_pos is not None:
            # choose the alias whose position is nearest to order_pos
            best = min(alias_matches, key=lambda x: abs(x[0] - order_pos))
        else:
            # no explicit order word: prefer the later-occurring alias (often correct)
            alias_matches.sort(key=lambda x: x[0])
            best = alias_matches[1] if len(alias_matches) > 1 else alias_matches[0]
        user_symbol = best[1]

    actual_symbol = find_best_symbol(user_symbol, broker_map)
    if not actual_symbol:
        raise ValueError(f"Could not find a matching symbol for {user_symbol}")
    data['instrument'] = actual_symbol

    # Extract entry prices (before SL or TP), excluding TP and SL values
    # Remove TP/SL patterns and split at SL/TP keywords
    entry_signal = re.split(r'(?:SL|TP)[^\d]*\d+\.?\d*', cleaned_signal, flags=re.IGNORECASE)[0]
    entry_prices = []
    if data['instrument'] and data['order_type']:
        # Find the order type in the signal, then extract all numbers after it up to the next keyword
        order_type_pattern = re.compile(rf'{data["order_type"]}', re.IGNORECASE)
        match = order_type_pattern.search(entry_signal)
        if match:
            after_order_type = entry_signal[match.end():]
            # Remove any non-numeric, non-space, non-dash characters
            after_order_type = re.sub(r'[^\d\.\-\s]', ' ', after_order_type)
            # Extract all numbers (including ranges)
            entry_prices = re.findall(r'\d+\.?\d*', after_order_type)
        # fallback: get all numbers in entry_signal if above fails
        if not entry_prices:
            entry_prices = re.findall(r'\d+\.?\d*', entry_signal)
    
    # Get current market price (use test_prices when in test_mode)
    if test_mode:
        if test_prices and data['instrument'] in test_prices:
            tp = test_prices[data['instrument']]
            data['market_price'] = tp['ask'] if data['order_type'] == 'BUY' else tp['bid']
        else:
            raise ValueError(f"Test price not provided for {data['instrument']}")
    else:
        tick = mt5.symbol_info_tick(data['instrument'])
        if not tick:
            # Check if symbol exists and is enabled
            symbol_info = mt5.symbol_info(data['instrument'])
            if not symbol_info:
                raise ValueError(f"Symbol {data['instrument']} not found in broker")
            if not symbol_info.visible:
                # Try to enable symbol for quotes
                if not mt5.symbol_select(data['instrument'], True):
                    raise ValueError(f"Symbol {data['instrument']} exists but cannot be enabled for trading")
                tick = mt5.symbol_info_tick(data['instrument'])
                if not tick:
                    raise ValueError(f"Unable to get market price for {data['instrument']} even after enabling")
        # Store market price based on order type
        data['market_price'] = tick.ask if data["order_type"] == "BUY" else tick.bid
    
    # Set entry price - either from signal or current market price
    print(f"Entry prices found: {entry_prices}")
    if entry_prices:
        data["entry_price"] = float(entry_prices[0])
    else:
        # If no entry price found, use current market price (market order)
        data["entry_price"] = data['market_price']
        
    # Suggest order type and flash warning, do not change order_type
    price_diff = data['market_price'] * 0.00001  # Small buffer for comparison
    suggestions = []
    warning = None
    if abs(data["entry_price"] - data['market_price']) <= price_diff:
        warning = f"Entry price ({data['entry_price']}) is very close to market price ({data['market_price']}). This will likely be executed as a market order."
        suggestions.append(data['order_type'])
    else:
        if data["order_type"] == "BUY":
            if data["entry_price"] < data['market_price'] - price_diff:
                warning = f"Entry price ({data['entry_price']}) is below market price ({data['market_price']}). Suggested order type: BUY_LIMIT."
                suggestions.append("BUY_LIMIT")
            elif data["entry_price"] > data['market_price'] + price_diff:
                warning = f"Entry price ({data['entry_price']}) is above market price ({data['market_price']}). Suggested order type: BUY_STOP."
                suggestions.append("BUY_STOP")
        elif data["order_type"] == "SELL":
            if data["entry_price"] > data['market_price'] + price_diff:
                warning = f"Entry price ({data['entry_price']}) is above market price ({data['market_price']}). Suggested order type: SELL_LIMIT."
                suggestions.append("SELL_LIMIT")
            elif data["entry_price"] < data['market_price'] - price_diff:
                warning = f"Entry price ({data['entry_price']}) is below market price ({data['market_price']}). Suggested order type: SELL_STOP."
                suggestions.append("SELL_STOP")
    if suggestions:
        data["order_type_suggestion"] = suggestions
    if warning:
        data["warning"] = warning

    # Extract stop loss (SL).
    # Accept common OCR variants such as 'SI' and allow optional ':' or spaces.
    # Examples matched: 'SL1200', 'SL 1200', 'SL:1200', 'SI 120600'
    sl_match = re.search(r"\b(?:SL|SI)[:\s]*?(\d+\.?\d*)", cleaned_signal, re.IGNORECASE)
    if sl_match:
        try:
            data["stop_loss"] = float(sl_match.group(1))
        except Exception:
            data["stop_loss"] = None

    # Extract take profits (TP)
    tp_matches = re.findall(r'TP\d+\.?\d*', cleaned_signal, re.IGNORECASE)
    for tp in tp_matches:
        tp_price = re.search(r'\d+\.?\d*', tp)
        if tp_price:
            data["take_profits"].append(float(tp_price.group(0)))

    # Remove duplicate take profits
    data["take_profits"] = list(dict.fromkeys(data["take_profits"]))

    # Remove market_price from returned data as it's only used internally
    if 'market_price' in data:
        del data['market_price']

    # Update user stats if user is provided
    if user:
        user.signals_parsed += 1
        # Will increment total_trades when order is actually placed
        
    return data
