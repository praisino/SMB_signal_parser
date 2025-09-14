import requests
from urllib3.exceptions import InsecureRequestWarning
import sys

# Suppress only the single warning from urllib3 needed.
requests.packages.urllib3.disable_warnings(category=InsecureRequestWarning)

def test_connection(url):
    try:
        # Try with HTTPS verification disabled first
        response = requests.get(url, verify=False, timeout=5)
        print(f"Connection successful (verify=False)!")
        print(f"Status code: {response.status_code}")
        return True
    except requests.exceptions.SSLError as e:
        print(f"SSL Error: {e}")
    except requests.exceptions.ConnectionError as e:
        print(f"Connection Error: {e}")
    except requests.exceptions.Timeout as e:
        print(f"Timeout Error: {e}")
    except requests.exceptions.RequestException as e:
        print(f"Error: {e}")
    return False

if __name__ == "__main__":
    urls = [
        "https://52.56.168.219:8000/docs",  # Test HTTPS
        "http://52.56.168.219:8000/docs"    # Test HTTP
    ]
    
    print("Testing backend connectivity...")
    for url in urls:
        print(f"\nTrying {url}:")
        test_connection(url)
