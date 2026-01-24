
import requests
import json
import logging

logging.basicConfig(level=logging.INFO)

def dump_match():
    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    match_id = 4813374
    url = f"https://www.fotmob.com/api/matchDetails?matchId={match_id}"
    
    print(f"Fetching {url}...")
    try:
        resp = requests.get(url, headers=headers)
        print(f"Status: {resp.status_code}")
        
        data = resp.json()
        with open("match_dump.json", "w") as f:
            json.dump(data, f, indent=2)
            
        print("✅ Dumped to match_dump.json")
            
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    dump_match()
