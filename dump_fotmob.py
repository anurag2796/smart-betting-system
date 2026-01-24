
import requests
import json
import logging

logging.basicConfig(level=logging.INFO)

def dump_fotmob():
    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    # Try different tabs
    url = "https://www.fotmob.com/api/leagues?id=47&tab=matches"
    
    print(f"Fetching {url}...")
    try:
        resp = requests.get(url, headers=headers)
        print(f"Status: {resp.status_code}")
        
        data = resp.json()
        with open("fotmob_dump.json", "w") as f:
            json.dump(data, f, indent=2)
            
        print("✅ Dumped to fotmob_dump.json")
        
        # Quick inspection
        print("Keys:", data.keys())
        if 'matches' in data:
            print("Matches keys:", data['matches'].keys())
            
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    dump_fotmob()
