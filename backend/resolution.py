from fuzzywuzzy import process
import logging

class EntityResolver:
    def __init__(self):
        self.team_map = {} # Cache: ExternalName -> InternalName
        # Pre-populate with known tricky ones
        self.known_mappings = {
            "Manchester United": "Man United",
            "Manchester City": "Man City",
            "Nottingham Forest": "Nott'm Forest",
            "Wolverhampton Wanderers": "Wolves",
            "Tottenham Hotspur": "Tottenham",
            "Sheffield United": "Sheffield United",
            "Newcastle United": "Newcastle",
            "Brighton and Hove Albion": "Brighton",
            "West Ham United": "West Ham",
            "Luton Town": "Luton",
            "Leeds United": "Leeds",
            "Leicester City": "Leicester",
            "West Bromwich Albion": "West Brom",
            "Queens Park Rangers": "QPR"
        }
        
    def resolve(self, external_name, canonical_names):
        """
        Maps an external team name to one of the canonical names.
        """
        # 1. Check exact match
        if external_name in canonical_names:
            return external_name
            
        # 2. Check known static cache
        if external_name in self.known_mappings:
            mapped = self.known_mappings[external_name]
            if mapped in canonical_names:
                return mapped
        
        # 3. Check dynamic cache
        if external_name in self.team_map:
            return self.team_map[external_name]
        
        # 4. Fuzzy Match
        # Extract best match
        best_match, score = process.extractOne(external_name, canonical_names)
        
        if score > 85: # High confidence
            self.team_map[external_name] = best_match
            print(f"Resolved '{external_name}' -> '{best_match}' (Score: {score})")
            return best_match
        
        # 5. Fallback/Failure
        print(f"WARNING: Could not resolve '{external_name}' (Best: {best_match}, Score: {score})")
        return None
