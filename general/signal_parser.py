import json
import re
import MetaTrader5 as mt5
import difflib

# Canonical aliases for common indices and metals
CANONICAL_ALIASES = {
    # Metals
    "XAUUSD": [
        "XAUUSD", "GOLD", "XAU", "GOLDUSD", "XAUUSDM", "GOLD.M", "GOLDmicro", "GOLDpro", "GOLD-USD", "XAUM", "XAUUSDm",
        "GC", "GCM", "GOLD Futures"
    ],
    "XAGUSD": [
        "XAGUSD", "SILVER", "XAG", "SILVERUSD", "XAGUSDM", "SILVER.M", "SILVERmicro", "SILVERpro", "SILVER-USD", "XAGM", "XAGUSDm",
        "SI", "SIM", "SILVER Futures"
    ],
    "XPTUSD": [
        "XPTUSD", "PLATINUM", "XPT", "PLATINUMUSD", "XPTUSDM", "PLATINUM.M", "PLATINUMmicro", "PLATINUMpro", "PLATINUM-USD", "XPTM", "XPTUSDm",
        "PL", "PLM", "PLATINUM Futures"
    ],
    "XPDUSD": [
        "XPDUSD", "PALLADIUM", "XPD", "PALLADIUMUSD", "XPDUSDM", "PALLADIUM.M", "PALLADIUMmicro", "PALLADIUMpro", "PALLADIUM-USD", "XPDM", "XPDUSDm",
        "PA", "PAM", "PALLADIUM Futures"
    ],
    "HG": [
        "HG", "COPPER", "COPPERUSD", "HGM", "COPPER.M", "COPPERmicro", "COPPERpro", "COPPER-USD",
        "HG Futures"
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

    # Crosses (Minor Pairs)
    "EURJPY": [
        "EURJPY", "EURJPYM", "EURJPYm", "EUR/JPY", "EURJPYpro", "EURJPYmicro", "EURJPY.std", "EURJPY-cent"
    ],
    "GBPJPY": [
        "GBPJPY", "GBPJPYM", "GBPJPYm", "GBP/JPY", "GBPJPYpro", "GBPJPYmicro", "GBPJPY.std", "GBPJPY-cent"
    ],
    "EURGBP": [
        "EURGBP", "EURGBPM", "EURGBPm", "EUR/GBP", "EURGBPpro", "EURGBPmicro", "EURGBP.std", "EURGBP-cent"
    ],
    "CADJPY": [
        "CADJPY", "CADJPYM", "CADJPYm", "CAD/JPY", "CADJPYpro", "CADJPYmicro", "CADJPY.std", "CADJPY-cent"
    ],
    "AUDJPY": [
        "AUDJPY", "AUDJPYM", "AUDJPYm", "AUD/JPY", "AUDJPYpro", "AUDJPYmicro", "AUDJPY.std", "AUDJPY-cent"
    ],
    "CHFJPY": [
        "CHFJPY", "CHFJPYM", "CHFJPYm", "CHF/JPY", "CHFJPYpro", "CHFJPYmicro", "CHFJPY.std", "CHFJPY-cent"
    ],
    "EURCAD": [
        "EURCAD", "EURCADM", "EURCADm", "EUR/CAD", "EURCADpro", "EURCADmicro", "EURCAD.std", "EURCAD-cent"
    ],
    "GBPCAD": [
        "GBPCAD", "GBPCADM", "GBPCADm", "GBP/CAD", "GBPCADpro", "GBPCADmicro", "GBPCAD.std", "GBPCAD-cent"
    ],
    "AUDCAD": [
        "AUDCAD", "AUDCADM", "AUDCADm", "AUD/CAD", "AUDCADpro", "AUDCADmicro", "AUDCAD.std", "AUDCAD-cent"
    ],
    "AUDCHF": [
        "AUDCHF", "AUDCHFM", "AUDCHFm", "AUD/CHF", "AUDCHFpro", "AUDCHFmicro", "AUDCHF.std", "AUDCHF-cent"
    ],
    "AUDNZD": [
        "AUDNZD", "AUDNZDM", "AUDNZDm", "AUD/NZD", "AUDNZDpro", "AUDNZDmicro", "AUDNZD.std", "AUDNZD-cent"
    ],
    "CADCHF": [
        "CADCHF", "CADCHFM", "CADCHFm", "CAD/CHF", "CADCHFpro", "CADCHFmicro", "CADCHF.std", "CADCHF-cent"
    ],
    "EURAUD": [
        "EURAUD", "EURAUDM", "EURAUDm", "EUR/AUD", "EURAUDpro", "EURAUDmicro", "EURAUD.std", "EURAUD-cent"
    ],
    "EURCHF": [
        "EURCHF", "EURCHFM", "EURCHFm", "EUR/CHF", "EURCHFpro", "EURCHFmicro", "EURCHF.std", "EURCHF-cent"
    ],
    "EURNZD": [
        "EURNZD", "EURNZDM", "EURNZDm", "EUR/NZD", "EURNZDpro", "EURNZDmicro", "EURNZD.std", "EURNZD-cent"
    ],
    "GBPAUD": [
        "GBPAUD", "GBPAUDM", "GBPAUDm", "GBP/AUD", "GBPAUDpro", "GBPAUDmicro", "GBPAUD.std", "GBPAUD-cent"
    ],
    "GBPNZD": [
        "GBPNZD", "GBPNZDM", "GBPNZDm", "GBP/NZD", "GBPNZDpro", "GBPNZDmicro", "GBPNZD.std", "GBPNZD-cent"
    ],
    "GBPCHF": [
        "GBPCHF", "GBPCHFM", "GBPCHFm", "GBP/CHF", "GBPCHFpro", "GBPCHFmicro", "GBPCHF.std", "GBPCHF-cent"
    ],
    "NZDCAD": [
        "NZDCAD", "NZDCADM", "NZDCADm", "NZD/CAD", "NZDCADpro", "NZDCADmicro", "NZDCAD.std", "NZDCAD-cent"
    ],
    "NZDCHF": [
        "NZDCHF", "NZDCHFM", "NZDCHFm", "NZD/CHF", "NZDCHFpro", "NZDCHFmicro", "NZDCHF.std", "NZDCHF-cent"
    ],
    "NZDJPY": [
        "NZDJPY", "NZDJPYM", "NZDJPYm", "NZD/JPY", "NZDJPYpro", "NZDJPYmicro", "NZDJPY.std", "NZDJPY-cent"
    ],

    # Exotics
    # "AUDHUF": [
    #     "AUDHUF", "AUDHUFM", "AUDHUFm", "AUD/HUF", "AUDHUFpro", "AUDHUFmicro", "AUDHUF.std", "AUDHUF-cent"
    # ],
    # "AUDMXN": [
    #     "AUDMXN", "AUDMXNM", "AUDMXNm", "AUD/MXN", "AUDMXNpro", "AUDMXNmicro", "AUDMXN.std", "AUDMXN-cent"
    # ],
    # "AUDNOK": [
    #     "AUDNOK", "AUDNOKM", "AUDNOKm", "AUD/NOK", "AUDNOKpro", "AUDNOKmicro", "AUDNOK.std", "AUDNOK-cent"
    # ],
    # "AUDPLN": [
    #     "AUDPLN", "AUDPLNM", "AUDPLNm", "AUD/PLN", "AUDPLNpro", "AUDPLNmicro", "AUDPLN.std", "AUDPLN-cent"
    # ],
    # "AUDSEK": [
    #     "AUDSEK", "AUDSEKM", "AUDSEKm", "AUD/SEK", "AUDSEKpro", "AUDSEKmicro", "AUDSEK.std", "AUDSEK-cent"
    # ],
    # "EURMXN": [
    #     "EURMXN", "EURMXNM", "EURMXNm", "EUR/MXN", "EURMXNpro", "EURMXNmicro", "EURMXN.std", "EURMXN-cent"
    # ],
    # "EURRUB": [
    #     "EURRUB", "EURRUBM", "EURRUBm", "EUR/RUB", "EURRUBpro", "EURRUBmicro", "EURRUB.std", "EURRUB-cent"
    # ],
    # "EURTRY": [
    #     "EURTRY", "EURTRYM", "EURTRYm", "EUR/TRY", "EURTRYpro", "EURTRYmicro", "EURTRY.std", "EURTRY-cent"
    # ],
    # "EURZAR": [
    #     "EURZAR", "EURZARM", "EURZARm", "EUR/ZAR", "EURZARpro", "EURZARmicro", "EURZAR.std", "EURZAR-cent"
    # ],
    # "GBPNOK": [
    #     "GBPNOK", "GBPNOKM", "GBPNOKm", "GBP/NOK", "GBPNOKpro", "GBPNOKmicro", "GBPNOK.std", "GBPNOK-cent"
    # ],
    # "GBPSEK": [
    #     "GBPSEK", "GBPSEKM", "GBPSEKm", "GBP/SEK", "GBPSEKpro", "GBPSEKmicro", "GBPSEK.std", "GBPSEK-cent"
    # ],
    # "USDBRL": [
    #     "USDBRL", "USDBRLM", "USDBRLm", "USD/BRL", "USDBRLpro", "USDBRLmicro", "USDBRL.std", "USDBRL-cent"
    # ],
    # "USDCNH": [
    #     "USDCNH", "USDCNHM", "USDCNHm", "USD/CNH", "USDCNHpro", "USDCNHmicro", "USDCNH.std", "USDCNH-cent"
    # ],
    # "USDCZK": [
    #     "USDCZK", "USDCZKM", "USDCZKm", "USD/CZK", "USDCZKpro", "USDCZKmicro", "USDCZK.std", "USDCZK-cent"
    # ],
    # "USDDKK": [
    #     "USDDKK", "USDDKKM", "USDDKKm", "USD/DKK", "USDDKKpro", "USDDKKmicro", "USDDKK.std", "USDDKK-cent"
    # ],
    # "USDHKD": [
    #     "USDHKD", "USDHKDM", "USDHKDm", "USD/HKD", "USDHKDpro", "USDHKDmicro", "USDHKD.std", "USDHKD-cent"
    # ],
    # "USDHUF": [
    #     "USDHUF", "USDHUFM", "USDHUFm", "USD/HUF", "USDHUFpro", "USDHUFmicro", "USDHUF.std", "USDHUF-cent"
    # ],
    # "USDINR": [
    #     "USDINR", "USDINRM", "USDINRm", "USD/INR", "USDINRpro", "USDINRmicro", "USDINR.std", "USDINR-cent"
    # ],
    # "USDMXN": [
    #     "USDMXN", "USDMXNM", "USDMXNm", "USD/MXN", "USDMXNpro", "USDMXNmicro", "USDMXN.std", "USDMXN-cent"
    # ],
    # "USDNOK": [
    #     "USDNOK", "USDNOKM", "USDNOKm", "USD/NOK", "USDNOKpro", "USDNOKmicro", "USDNOK.std", "USDNOK-cent"
    # ],
    # "USDPLN": [
    #     "USDPLN", "USDPLNM", "USDPLNm", "USD/PLN", "USDPLNpro", "USDPLNmicro", "USDPLN.std", "USDPLN-cent"
    # ],
    # "USDRUB": [
    #     "USDRUB", "USDRUBM", "USDRUBm", "USD/RUB", "USDRUBpro", "USDRUBmicro", "USDRUB.std", "USDRUB-cent"
    # ],
    # "USDSEK": [
    #     "USDSEK", "USDSEKM", "USDSEKm", "USD/SEK", "USDSEKpro", "USDSEKmicro", "USDSEK.std", "USDSEK-cent"
    # ],
    # "USDTRY": [
    #     "USDTRY", "USDTRYM", "USDTRYm", "USD/TRY", "USDTRYpro", "USDTRYmicro", "USDTRY.std", "USDTRY-cent"
    # ],
    # "USDZAR": [
    #     "USDZAR", "USDZARM", "USDZARm", "USD/ZAR", "USDZARpro", "USDZARmicro", "USDZAR.std", "USDZAR-cent"
    # ],
    # "USDAED": [
    #     "USDAED", "USDAEDm", "USD/AED"
    # ],
    # "USDAMD": [
    #     "USDAMD", "USDAMDm", "USD/AMD"
    # ],
    # "USDARS": [
    #     "USDARS", "USDARSm", "USD/ARS"
    # ],
    # "USDBDT": [
    #     "USDBDT", "USDBDTm", "USD/BDT"
    # ],
    # "USDBGN": [
    #     "USDBGN", "USDBGNm", "USD/BGN"
    # ],
    # "USDBHD": [
    #     "USDBHD", "USDBHDm", "USD/BHD"
    # ],
    # "USDBND": [
    #     "USDBND", "USDBNDm", "USD/BND"
    # ],
    # "USDCLP": [
    #     "USDCLP", "USDCLPm", "USD/CLP"
    # ],
    # "USDCNY": [
    #     "USDCNY", "USDCNYm", "USD/CNY"
    # ],
    # "USDCOP": [
    #     "USDCOP", "USDCOPm", "USD/COP"
    # ],
    # "USDDZD": [
    #     "USDDZD", "USDDZDm", "USD/DZD"
    # ],
    # "USDEGP": [
    #     "USDEGP", "USDEGPm", "USD/EGP"
    # ],
    # "USDGEL": [
    #     "USDGEL", "USDGELm", "USD/GEL"
    # ],
    # "USDGHS": [
    #     "USDBHS", "USDGHSm", "USD/GHS"
    # ],
    # "USDIDR": [
    #     "USDIDR", "USDIDRm", "USD/IDR"
    # ],
    # "USDISK": [
    #     "USDISK", "USDISKm", "USD/ISK"
    # ],
    # "USDJOD": [
    #     "USDJOD", "USDJODm", "USD/JOD"
    # ],
    # "USDKES": [
    #     "USDKES", "USDKESm", "USD/KES"
    # ],
    # "USDKGS": [
    #     "USDKGS", "USDKGSm", "USD/KGS"
    # ],
    # "USDKRW": [
    #     "USDKRW", "USDKRWm", "USD/KRW"
    # ],
    # "USDKWD": [
    #     "USDKWD", "USDKWDm", "USD/KWD"
    # ],
    # "USDKZT": [
    #     "USDKZT", "USDKZTm", "USD/KZT"
    # ],
    # "USDLBP": [
    #     "USDLBP", "USDLBPm", "USD/LBP"
    # ],
    # "USDLKR": [
    #     "USDLKR", "USDLKRm", "USD/LKR"
    # ],
    # "USDMAD": [
    #     "USDMAD", "USDMADm", "USD/MAD"
    # ],
    # "USDMYR": [
    #     "USDMYR", "USDMYRm", "USD/MYR"
    # ],
    # "USDNGN": [
    #     "USDNGN", "USDNGNm", "USD/NGN"
    # ],
    # "USDNPR": [
    #     "USDNPR", "USDNPRm", "USD/NPR"
    # ],
    # "USDOMR": [
    #     "USDOMR", "USDOMRm", "USD/OMR"
    # ],
    # "USDPHP": [
    #     "USDPHP", "USDPHPm", "USD/PHP"
    # ],
    # "USDPKR": [
    #     "USDPKR", "USDPKRm", "USD/PKR"
    # ],
    # "USDQAR": [
    #     "USDQAR", "USDQARm", "USD/QAR"
    # ],
    # "USDRON": [
    #     "USDRON", "USDRONm", "USD/RON"
    # ],
    # "USDRUR": [
    #     "USDRUR", "USDRURm", "USD/RUR"
    # ],
    # "USDSAR": [
    #     "USDSAR", "USDSARm", "USD/SAR"
    # ],
    # "USDSYP": [
    #     "USDSYP", "USDSYPm", "USD/SYP"
    # ],
    # "USDTJS": [
    #     "USDTJS", "USDTJSm", "USD/TJS"
    # ],
    # "USDTMT": [
    #     "USDTMT", "USDTMTm", "USD/TMT"
    # ],
    # "USDTND": [
    #     "USDTND", "USDTNDm", "USD/TND"
    # ],
    # "USDTWD": [
    #     "USDTWD", "USDTWDm", "USD/TWD"
    # ],
    # "USDUAH": [
    #     "USDUAH", "USDUAHm", "USD/UAH"
    # ],
    # "USDUGX": [
    #     "USDUGX", "USDUGXm", "USD/UGX"
    # ],
    # "USDUZS": [
    #     "USDUZS", "USDUZSm", "USD/UZS"
    # ],
    # "USDVND": [
    #     "USDVND", "USDVNDm", "USD/VND"
    # ],
    # "USDVUV": [
    #     "USDVUV", "USDVUVm", "USD/VUV"
    # ],
    # "USDXOF": [
    #     "USDXOF", "USDXOFm", "USD/XOF"
    # ],
    # "USDHRK": [
    #     "USDHRK", "USDHRKm", "USD/HRK"
    # ],

    # Indices (US)
    "US30": [
        "US30", "DJI", "DOW", "DOWJONES", "DOW JONES", "DJIA", "US30M", "US30cash", "US30Index", "US30_x10", "WS30", "DOWUSD", "DJIUSD",
        "^DJI"
    ],
    "NAS100": [
        "NAS100", "NASDAQ", "NASDAQ100", "NAS", "NAS100M", "NAS100cash", "NAS100Index", "USTEC", "USTECM", "NASUSD", "NAS100USD",
        "^IXIC"
    ],
    "SPX500": [
        "SPX500", "S&P500", "SP500", "S&P", "SPX", "SPX500M", "SPX500cash", "SPX500Index", "US500", "US500M", "SPXUSD", "SP500USD",
        "^GSPC"
    ],
    "US2000": [
        "US2000", "RUSSELL2000", "RUT", "US2000M", "US2000cash", "US2000Index", "RUTUSD",
        "^RUT"
    ],
    "VIX": [
        "VIX", "VIXIndex", "VIXM", "VIXcash", "VIXUSD",
        "^VIX"
    ],

    # Indices (Europe/Asia)
    "DE30": [
        "DE30", "GER30", "DAX", "DAX30", "DE30M", "DE30cash", "DE30Index", "GER30M", "DAXM", "DAXEUR",
        "^GDAXI"
    ],
    "UK100": [
        "UK100", "FTSE100", "FTSE", "UK100M", "UK100cash", "UK100Index", "FTSEGBP",
        "^FTSE"
    ],
    "FR40": [
        "FR40", "CAC40", "FRA40", "FR40M", "FR40cash", "FR40Index", "CACM", "CACEUR",
        "^FCHI"
    ],
    "JP225": [
        "JP225", "NIKKEI", "NIKKEI225", "JP225M", "JP225cash", "JP225Index", "N225", "N225JPY",
        "^N225"
    ],
    "HK50": [
        "HK50", "HANGSENG", "HSI", "HK50M", "HK50cash", "HK50Index", "HSIHKD",
        "^HSI"
    ],
    "AUS200": [
        "AUS200", "ASX200", "AUS200M", "AUS200cash", "AUS200Index", "ASXAUD",
        "^AXJO"
    ],
    "EU50": [
        "EU50", "STOXX50", "EU50M", "EU50cash", "EU50Index", "STOXXEUR",
        "^STOXX50E"
    ],
    "ES35": [
        "ES35", "IBEX35", "ES35M", "ES35cash", "ES35Index", "IBEXEUR",
        "^IBEX"
    ],
    "IT40": [
        "IT40", "FTSEMIB", "IT40M", "IT40cash", "IT40Index", "MIBEUR",
        "^FTMIB"
    ],
    "CN50": [
        "CN50", "CHINA50", "CN50M", "CN50cash", "CN50Index", "A50CNY",
        "^FTXIN9"
    ],

    # Commodities - Energy
    "WTI": [
        "WTI", "USOIL", "OIL", "OIL.WTI", "WTICrude", "USOILM", "WTIUSD",
        "CL", "CLM", "CRUDE", "CRUDEOIL"
    ],
    "BRENT": [
        "BRENT", "UKOIL", "OIL.BRENT", "BRENTCrude", "UKOILM", "BRENTUSD",
        "BRN", "BRNM"
    ],
    "NG": [
        "NG", "NATURALGAS", "NATGAS", "NGM", "NATURALGAS.M", "NGUSD",
        "NG Futures"
    ],

    # Commodities - Agricultural
    # "CORN": [
    #     "CORN", "CORNUSD", "CORNM", "CORN.M",
    #     "ZC", "ZCM"
    # ],
    # "WHEAT": [
    #     "WHEAT", "WHEATUSD", "WHEATM", "WHEAT.M",
    #     "ZW", "ZWM"
    # ],
    # "SOYBEAN": [
    #     "SOYBEAN", "SOYBEANUSD", "SOYBEANM", "SOYBEAN.M",
    #     "ZS", "ZSM"
    # ],
    # "COFFEE": [
    #     "COFFEE", "COFFEEUSD", "COFFEEM", "COFFEE.M",
    #     "KC", "KCM"
    # ],
    # "SUGAR": [
    #     "SUGAR", "SUGARUSD", "SUGARM", "SUGAR.M",
    #     "SB", "SBM"
    # ],
    # "COTTON": [
    #     "COTTON", "COTTONUSD", "COTTONM", "COTTON.M",
    #     "CT", "CTM"
    # ],
    # "COCOA": [
    #     "COCOA", "COCOAUSD", "COCOAM", "COCOA.M",
    #     "CC", "CCM"
    # ],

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
    "BCHUSD": [
        "BCHUSD", "BCHUSDM", "BCH", "BCH-USD", "BCHUSDm"
    ],
    "SOLUSD": [
        "SOLUSD", "SOLUSDM", "SOL", "SOL-USD", "SOLUSDm"
    ],
    "ADAUSD": [
        "ADAUSD", "ADAUSDM", "ADA", "ADA-USD", "ADAUSDm"
    ],
    "DOTUSD": [
        "DOTUSD", "DOTUSDM", "DOT", "DOT-USD", "DOTUSDm"
    ],
    "LINKUSD": [
        "LINKUSD", "LINKUSDM", "LINK", "LINK-USD", "LINKUSDm"
    ],
    "BNBUSD": [
        "BNBUSD", "BNBUSDM", "BNB", "BNB-USD", "BNBUSDm"
    ],
    "DOGEUSD": [
        "DOGEUSD", "DOGEUSDM", "DOGE", "DOGE-USD", "DOGEUSDm"
    ],
    "TRXUSD": [
        "TRXUSD", "TRXUSDM", "TRX", "TRX-USD", "TRXUSDm"
    ],
    "AVAXUSD": [
        "AVAXUSD", "AVAXUSDM", "AVAX", "AVAX-USD", "AVAXUSDm"
    ],
    "MATICUSD": [
        "MATICUSD", "MATICUSDM", "MATIC", "MATIC-USD", "MATICUSDm"
    ],
    "UNIUSD": [
        "UNIUSD", "UNIUSDM", "UNI", "UNI-USD", "UNIUSDm"
    ],
    "USDTUSD": [
        "USDTUSD", "USDTUSDM", "USDT", "USDT-USD", "USDTUSDm",
        "MBTUSD", "MBTUSDm"
    ],
    # "USDCUSD": [
    #     "USDCUSD", "USDCUSDM", "USDC", "USDC-USD", "USDCUSDm"
    # ],
    # "COMPUSD": [
    #     "COMPUSD", "COMPUSDM", "COMP", "COMP-USD", "COMPUSDm"
    # ],
    # "BSVUSD": [
    #     "BSVUSD", "BSVUSDM", "BSV", "BSV-USD", "BSVUSDm"
    # ],

    # Stocks
#     "AAPL": [
#         "AAPL", "AAPLm", "AAPL-USD"
#     ],
#     "AMZN": [
#         "AMZN", "AMZNm", "AMZN-USD"
#     ],
#     "GOOGL": [
#         "GOOGL", "GOOGLm", "GOOGL-USD"
#     ],
#     "GOOG": [
#         "GOOG", "GOOGm", "GOOG-USD"
#     ],
#     "MSFT": [
#         "MSFT", "MSFTm", "MSFT-USD"
#     ],
#     "TSLA": [
#         "TSLA", "TSLAm", "TSLA-USD"
#     ],
#     "NVDA": [
#         "NVDA", "NVDAm", "NVDA-USD"
#     ],
#     "META": [
#         "META", "METAm", "META-USD"
#     ],
#     "BRK.A": [
#         "BRK.A", "BRKAm", "BRK.A-USD"
#     ],

#     # Add more as needed for your broker's offerings...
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
    # Fix likely OCR errors where ':' is used instead of '.' in prices
    signal = re.sub(r'(\d+):(\d+)', r'\1.\2', signal)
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
    # Convert stop loss variations to SL (case insensitive)
    signal = re.sub(r"stop loss", "SL", signal, flags=re.IGNORECASE)
    signal = re.sub(r"\bsi\b", "SL", signal, flags=re.IGNORECASE)
    # Convert take profit to TP (case insensitive)
    signal = re.sub(r"take profit", "TP", signal, flags=re.IGNORECASE)

    return signal


def get_broker_symbol_map():
    """Builds a mapping from canonical base names to actual broker symbols."""
    if not mt5.initialize():
        raise RuntimeError("MT5 Initialization failed.")
    symbols = mt5.symbols_get()
    if not symbols:
        raise RuntimeError("Failed to get symbols from MT5")
    
    broker_map = {}
    
    # First, map all canonical aliases
    for s in symbols:
        name = s.name
        # Remove common suffixes for base comparison
        base = re.sub(r'(m|pro|micro|std|cent|_.*)$', '', name, flags=re.IGNORECASE)
        
        # Map through canonical aliases
        for canonical, aliases in CANONICAL_ALIASES.items():
            if base in aliases or name in aliases:
                broker_map.setdefault(canonical, []).append(name)
        
        # Add direct symbol mapping
        broker_map.setdefault(name, []).append(name)
        # Add base symbol mapping
        if base != name:
            broker_map.setdefault(base, []).append(name)
            
        # For currency pairs (6 chars), add both with and without separator
        if len(name) == 6 and name.isalpha():
            currency1, currency2 = name[:3], name[3:]
            formatted = f"{currency1}/{currency2}"
            broker_map.setdefault(formatted, []).append(name)
    
    # Debug: Print mapped symbols
    # print("Mapped symbols:")
    # for base, variants in broker_map.items():
    #     print(f"{base}: {variants}")
    
    return broker_map

def find_best_symbol(user_input, broker_map):
    """Find the best broker symbol for a user input using a multi-stage matching approach."""
    if not user_input:
        return None
        
    user_input_upper = user_input.upper().replace(" ", "").replace("/", "")
    
    # Get all broker symbols for easier searching
    all_symbols = [s for v in broker_map.values() for s in v]
    all_symbols_upper = [s.upper() for s in all_symbols]
    symbol_map = {s.upper(): s for s in all_symbols}  # Map uppercase to original
    
    # Stage 1: Direct match with broker symbols, case insensitive
    if user_input_upper in symbol_map:
        return symbol_map[user_input_upper]
    
    # Also add canonical aliases to all_symbols for better matching
    canonical_map = {}  # Map from alias to list of broker symbols
    for canonical, aliases in CANONICAL_ALIASES.items():
        broker_symbols = broker_map.get(canonical, [])
        if not broker_symbols:
            continue
        for alias in aliases:
            clean_alias = alias.upper().replace(" ", "").replace("/", "")
            canonical_map[clean_alias] = broker_symbols
            
    # Try matching against canonical aliases
    if user_input_upper in canonical_map:
        # Return the first broker symbol that matches this canonical form
        return canonical_map[user_input_upper][0]
    
    # Stage 2: Try currency pair variations if input is 6 characters
    if len(user_input_upper) == 6 and user_input_upper.isalpha():
        # Common suffixes for currency pairs
        variations = [
            user_input_upper,           # CADJPY
            f"{user_input_upper}M",     # CADJPYM
            f"{user_input_upper}m",     # CADJPYm
            f"{user_input_upper}.STD",  # CADJPY.STD
            f"{user_input_upper}PRO"    # CADJPYPRO
        ]
        # Try each variation
        for var in variations:
            if var in all_symbols_upper:
                return symbol_map[var]
        
        # If no exact match, look for symbols starting with the base pair
        matching_symbols = [s for s in all_symbols_upper if s.startswith(user_input_upper)]
        if matching_symbols:
            return symbol_map[matching_symbols[0]]
    
    # Stage 3: Try canonical aliases, case insensitive
    for canonical, aliases in CANONICAL_ALIASES.items():
        aliases_upper = [a.upper().replace(" ", "").replace("/", "") for a in aliases]
        if user_input_upper in aliases_upper:
            if canonical in broker_map:
                return broker_map[canonical][0]
    
    # Stage 4: Try base symbol match (without suffixes)
    base = re.sub(r'(m|pro|micro|std|cent|_.*)$', '', user_input_upper, flags=re.IGNORECASE)
    for symbol_upper in all_symbols_upper:
        if symbol_upper.startswith(base):
            return symbol_map[symbol_upper]
    
    # Stage 5: Fuzzy matching only for longer strings (to avoid false matches)
    if len(user_input_upper) >= 6:
        matches = difflib.get_close_matches(user_input_upper, all_symbols_upper, n=1, cutoff=0.8)
        if matches:
            return symbol_map[matches[0]]
    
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
    alias_matches = []  # list of (index, canonical/key, alias/search_term)
    tracked_terms = set()  # To avoid duplicates

    # Search canonical aliases first
    for canonical, aliases in CANONICAL_ALIASES.items():
        for alias in aliases:
            search_term = alias.upper().replace(" ", "").replace("/", "")
            if search_term in tracked_terms:
                continue
            idx = signal_upper.find(search_term)
            if idx != -1:
                alias_matches.append((idx, canonical, alias))
                tracked_terms.add(search_term)

    # Also search for direct broker_map keys (dynamic based on broker symbols)
    for key in broker_map:
        search_term = key.upper().replace(" ", "").replace("/", "")
        if search_term in tracked_terms:
            continue
        idx = signal_upper.find(search_term)
        if idx != -1:
            alias_matches.append((idx, key, search_term))
            tracked_terms.add(search_term)

    user_symbol = None
    if alias_matches:
        # Find order word position
        order_m = re.search(r"\b(BUY|SELL)\b", cleaned_signal, re.IGNORECASE)
        order_pos = order_m.start() if order_m else None
        
        # First, sort by match length (prefer longer matches)
        alias_matches.sort(key=lambda x: len(x[2]), reverse=True)
        
        if order_pos is not None:
            # Among the longest matches, choose the one nearest to order
            longest_len = len(alias_matches[0][2])
            longest_matches = [m for m in alias_matches if len(m[2]) == longest_len]
            best = min(longest_matches, key=lambda x: abs(x[0] - order_pos))
        else:
            # No order word: just take the longest match
            best = alias_matches[0]
        user_symbol = best[1]

    print(f"User symbol identified: {user_symbol}")

    if not user_symbol:
        # Look for currency pairs (6 chars) or other symbols (3+ chars)
        words = re.findall(r'\b[A-Z]{6}\b|\b[A-Z0-9]{3,}\b', signal_upper)  # Currency pairs or other symbols
        for word in words:
            actual = find_best_symbol(word, broker_map)
            if actual:
                user_symbol = word
                break

    # When using canonical form, get the actual broker symbol
    if user_symbol in CANONICAL_ALIASES:
        # Use the first available broker symbol for this canonical form
        for alias in CANONICAL_ALIASES[user_symbol]:
            if any(alias == s for v in broker_map.values() for s in v):
                actual_symbol = alias
                break
    
    # If not found in canonical aliases, try direct symbol matching
    if not actual_symbol:
        actual_symbol = find_best_symbol(user_symbol, broker_map)
        
    if not actual_symbol:
        if user_symbol in broker_map:  # Direct key fallback
            actual_symbol = broker_map[user_symbol][0]
            
    if not actual_symbol:
        raise ValueError(f"Could not find a matching symbol for {user_symbol}")
        
    data['instrument'] = actual_symbol

    # Extract entry prices (before SL or TP), excluding TP and SL values
    # Remove TP/SL patterns and split at SL/TP keywords
    entry_signal = re.split(r'(?:SL|TP)[^\d]*\d+\.?\d*', cleaned_signal, flags=re.IGNORECASE)[0]
    entry_prices = []
    if data['instrument']:
        if data['order_type']:
            # Find the order type in the signal, then extract all numbers after it up to the next keyword
            order_type_pattern = re.compile(rf'{data["order_type"]}', re.IGNORECASE)
            match = order_type_pattern.search(entry_signal)
            if match:
                after_order_type = entry_signal[match.end():]
                # Remove any non-numeric, non-space, non-dash characters
                after_order_type = re.sub(r'[^\d\.\-\s]', ' ', after_order_type)
                # Extract all numbers (including ranges)
                entry_prices = re.findall(r'\d+\.?\d*', after_order_type)
        # fallback: get all numbers in entry_signal if above fails or no order_type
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
        if data["order_type"] is None:
            data['market_price'] = (tick.ask + tick.bid) / 2  # Average if no order type
        else:
            data['market_price'] = tick.ask if data["order_type"] == "BUY" else tick.bid
    
    # Set entry price - either from signal or current market price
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
        elif data["order_type"] is None:
            # If no order type, suggest based on SL/TP relative to entry if available
            if data["stop_loss"] and data["take_profits"]:
                if data["stop_loss"] > data["entry_price"] and data["take_profits"][0] < data["entry_price"]:
                    suggestions.append("SELL")
                elif data["stop_loss"] < data["entry_price"] and data["take_profits"][0] > data["entry_price"]:
                    suggestions.append("BUY")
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
    tp_matches = re.findall(r'\bTP[:\s]*(\d+\.?\d*)', cleaned_signal, re.IGNORECASE)
    for tp in tp_matches:
        data["take_profits"].append(float(tp))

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


# Example usage
# Example test code (commented out)
# signal = """  
# $CADJPY 1hr
# 
# entry : 105.337
# + stop loss: 105:186
# take profit: 105:645 
# """
# cleaned_signal = clean_signals(signal)
# data = parse_signal_with_llm(cleaned_signal)
# print(json.dumps(data, indent=4))
