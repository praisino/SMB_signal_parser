# Easy Trader App
=================

A web-based application for MetaTrader 5 (MT5) trading, built with Flask and utilizing Socket.IO for real-time updates.

---

## Features

- User authentication and profile management
- Linking of MetaTrader 5 accounts for trading
- Real-time account information and trade updates
- Market price updates for subscribed symbols
- Trade signal parsing and execution (via text or image OCR)
- Upload screenshots of trade signals and extract text using OCR (Tesseract, portable, no admin rights required)
- Flash messages for user feedback
- Responsive and modern UI

---

## Requirements

- Python 3.x
- Flask
- MetaTrader 5 API
- Socket.IO for real-time updates
- [pytesseract](https://pypi.org/project/pytesseract/)
- [Pillow](https://pypi.org/project/Pillow/)
- [Tesseract-OCR Portable for Windows](https://sourceforge.net/projects/tesseract-ocr-alt/files/tesseract-ocr-3.02-win32-portable.zip/download) (bundled, no admin rights needed)

---

## Installation

1. **Clone the repository**
   ```sh
   git clone https://github.com/yourusername/mt5-trading-app.git
   cd mt5-trading-app/fx_trading_app
   ```

2. **Install Python dependencies**
   ```sh
   pip install -r requirements.txt
   ```

3. **Download and Extract Portable Tesseract**
   - Download the [Tesseract-OCR portable zip](https://github.com/UB-Mannheim/tesseract/wiki).
   - Extract the contents to `fx_trading_app/tesseract-portable/` so that `tesseract.exe` is at `fx_trading_app/tesseract-portable/tesseract.exe`.

4. **Configure MetaTrader 5 API credentials**
   - Edit `config.py` and set your MT5 account details as needed.

5. **Initialize the database (if needed)**
   ```sh
   flask db upgrade
   ```

6. **Run the application**
   ```sh
   flask run
   ```

---

## Usage Guide

### 1. Register and Log In

- Open your browser and go to `http://localhost:5000/`.
- Register a new account or log in with your credentials.

### 2. Link a MetaTrader 5 Account

- Navigate to your user profile.
- Click "Add/Link Account" and provide your MT5 account details.

### 3. View Account and Trade Information

- Your profile displays linked accounts, balances, open trades, and pending orders in real time.

### 4. Submit Trade Signals

- Go to "New Trade" from your profile.
- **Paste Signal Text:** Select "Paste Signal Text" and enter your trade signal in the textarea.
- **Upload Signal Screenshot:** Select "Upload Signal Screenshot" and upload an image file (PNG, JPG, etc.) containing your trade signal.
    - The app will extract the text from the image using OCR (no Tesseract installation required).
    - If OCR fails, a flash message will notify you.

### 5. Confirm and Execute Trades

- After submitting a signal, review the parsed trade details.
- Confirm to execute the trade on your linked MT5 account.

### 6. Manage Orders

- View, modify, or close open trades and pending orders from your profile.

---

## Troubleshooting

- **OCR Extraction Fails:**  
  Ensure `tesseract-portable/tesseract.exe` exists in your project. No admin rights or PATH changes are needed.
- **MetaTrader 5 Connection Issues:**  
  Double-check your MT5 credentials and ensure the MT5 terminal is running.
- **Flash Messages Not Visible:**  
  The UI displays flash messages at the top left for 15 seconds. Check your browser or CSS if not visible.

---

## Project Structure

* `app.py`: Main application file
* `models.py`: Database models
* `general/`: General routes, OCR utilities, and templates
* `auth/`: Authentication routes and templates
* `mt5/`: MetaTrader 5 integration
* `static/`: CSS and static assets
* `tesseract-portable/`: Bundled Tesseract OCR binary (no admin rights needed)
* `migrations/`: Database migration scripts
* `socketio_utils.py`: Socket.IO utility functions
* `config.py`: Configuration file
* `requirements.txt`: Dependencies file

---

## Contributing

Contributions are welcome! Please submit a pull request with your changes.

---

## License

This project is licensed under the MIT License.