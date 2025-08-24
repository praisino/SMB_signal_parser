# SmartMarketBuddy - Developer Guide

## Project Overview

SmartMarketBuddy is an intelligent trading assistant that interfaces with MetaTrader 5 (MT5) to provide automated trading capabilities. The application is built using Python and Flask, with a modern web interface rendered through PyWebView.

## Tech Stack

- **Backend:**
  - Python 3.12+
  - Flask (Web Framework)
  - Flask-SocketIO (Real-time Communication)
  - Flask-SQLAlchemy (ORM)
  - PyWebView (Desktop Integration)
  - MetaTrader5 (Trading Platform Integration)

- **Frontend:**
  - HTML5/CSS3
  - Bootstrap 5
  - JavaScript (Vanilla)
  - Socket.IO Client

- **Database:**
  - SQLite (Local Storage)
  - SQLite Cloud (Production)

- **Testing:**
  - Pytest
  - Flask-Testing

## Project Structure

```
SmartMarketBuddy/
├── app.py                 # Main Flask application
├── config.py             # Configuration management
├── models.py             # SQLAlchemy models
├── webview_launcher.py   # PyWebView desktop interface
├── socketio_utils.py     # WebSocket utilities
├── requirements.txt      # Python dependencies
│
├── auth/                 # Authentication module
│   ├── __init__.py
│   ├── auth.py          # Auth routes and logic
│   └── templates/       
│
├── general/             # Main application features
│   ├── __init__.py
│   ├── forms.py        # Form definitions
│   ├── general.py      # Main routes
│   ├── ocr_utils.py    # OCR functionality
│   ├── signal_parser.py # Trading signal parser
│   ├── sl_manager.py   # Stop-loss management
│   ├── utils.py        # Utility functions
│   └── templates/
│
├── static/             # Static assets
│   ├── css/
│   ├── js/
│   └── images/
│
├── templates/          # Global templates
│   └── base.html
│
├── migrations/         # Database migrations
│
└── tools/             # Development tools
    ├── run_e2e_server_client.py
    ├── run_signal_tests.py
    └── test_account_info_client.py
```

## Development Setup

1. Clone the repository:
   ```bash
   git clone https://github.com/praisino/SmartMarketBuddy.git
   cd SmartMarketBuddy
   ```

2. Create and activate virtual environment:
   ```bash
   python -m venv venv
   .\venv\Scripts\activate  # Windows
   source venv/bin/activate # Linux/Mac
   ```

3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

4. Set up MetaTrader 5:
   - Install MT5
   - Enable Expert Advisors
   - Configure WebRequest URLs
   - Log in to a broker account

5. Initialize the database:
   ```bash
   flask db upgrade
   ```

6. Run the application:
   ```bash
   # Development with hot reload
   python app.py

   # Desktop application
   python webview_launcher.py
   ```

## Key Components

### Authentication (`auth/`)
- User registration and login
- Session management
- Password hashing and verification

### General Features (`general/`)
- OCR for reading trading signals (`ocr_utils.py`)
- Signal parsing and validation (`signal_parser.py`)
- Stop-loss management system (`sl_manager.py`)
- Trading utilities and helpers (`utils.py`)

### Real-time Communication
- WebSocket connections via Flask-SocketIO
- Live trading updates
- Real-time signal processing

### MT5 Integration
- Account management
- Order placement and monitoring
- Market data access

## Database Management

### Models
- User (Authentication)
- TradingAccount (MT5 Account Info)
- TradeSignal (Signal Processing)
- Order (Trade Management)

### Migrations
```bash
# Initialize migrations
flask db init

# Create a migration
flask db migrate -m "migration description"

# Apply migrations
flask db upgrade
```

## Testing

```bash
# Run all tests
pytest

# Run specific test file
pytest tests/test_auth.py

# Run with coverage
pytest --cov=app tests/
```

## API Documentation

### MT5 Integration
```python
# Example: Place Market Order
def place_market_order(symbol: str, volume: float, order_type: str, sl: float = None, tp: float = None) -> bool:
    # Implementation details...
```

### Signal Parser
```python
# Example: Parse Trading Signal
def parse_signal(signal_text: str) -> dict:
    # Implementation details...
```

## Building for Distribution

1. Update version in `config.py`
2. Create installer package:
   ```bash
   cd Installer
   .\prepare_package.ps1
   ```
3. Test installation on clean system
4. Create GitHub release

## Contributing

1. Fork the repository
2. Create a feature branch
3. Write tests for new features
4. Ensure all tests pass
5. Submit pull request

### Code Style
- Follow PEP 8 guidelines
- Use type hints for function arguments
- Document complex functions and classes
- Keep functions focused and modular

## Deployment

### Development
- Local SQLite database
- Debug mode enabled
- Hot reload active

### Production
- SQLite Cloud database
- Debug mode disabled
- Error logging to file
- SSL certificate required

## Troubleshooting

Common issues and solutions:

1. MT5 Connection Issues
   - Check WebRequest settings
   - Verify broker connectivity
   - Ensure correct login credentials

2. Database Errors
   - Verify migrations are up to date
   - Check file permissions
   - Validate connection strings

3. PyWebView Display Issues
   - Update graphics drivers
   - Check Windows DPI settings
   - Verify browser backend availability

4. OCR Issues
   - Ensure tesseract-portable is properly extracted
   - Verify image quality and format
   - Check OCR configuration settings

## Security Considerations

- SSL/TLS required for production
- Password hashing using bcrypt
- MT5 credentials never stored
- Regular security audits required
- Input validation and sanitization
- Session management and timeout
- CSRF protection enabled
- XSS prevention measures

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE) for details.

## Additional Resources

- [User Guide](USER_GUIDE.md)
- [Deployment Guide](DEPLOYMENT.md)
- [API Documentation](API.md)
- [Contributing Guidelines](CONTRIBUTING.md)

## Credits

### Technologies
- [Python](https://www.python.org/)
- [Flask](https://flask.palletsprojects.com/)
- [AWS](https://aws.amazon.com/)
- [SQLite Cloud](https://sqlitecloud.io/)
- [Paystack](https://paystack.com/)
- [Bootstrap](https://getbootstrap.com/)
- [Socket.IO](https://socket.io/)

### Assets
- Stock market icons created by [Andy Horvath - Flaticon](https://www.flaticon.com/free-icons/stock-market)

---

© 2025 SmartMarketBuddy. All rights reserved.