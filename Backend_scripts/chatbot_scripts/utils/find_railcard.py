'''
Finds the closest railcard match and returns the full railcard name
'''
    
import json
import os
from sentence_transformers import SentenceTransformer
from sentence_transformers.util import cos_sim

def return_railcard_code(query):
    
    model = SentenceTransformer('all-MiniLM-L6-v2')
    
    # PATHS FOR UNIT TESTING
    # current_dir = os.path.dirname(__file__)
    # cards_path = os.path.join(current_dir, '..', 'Assets', 'cards.json')
    # cards_path = os.path.abspath(cards_path)
    # embeddings_path = os.path.join(current_dir, '..', 'Assets', 'card_embeddings.json')
    # embeddings_path = os.path.abspath(embeddings_path)
    
    cards_path = "Backend_scripts\chatbot_scripts\Assets\cards.json"
    with open(cards_path) as f:
        cards = json.load(f)
    
    embeddings_path = "Backend_scripts\chatbot_scripts\Assets\card_embeddings.json"
    with open(embeddings_path) as g:
        embeddings = json.load(g)
        
    def find_card_code(input, model, cards, embeddings):
        
        railcard = input.lower()
        railcard = railcard.title()
        
        railcard_types = list(cards.keys())
        vectors = list(embeddings.values())
          
        embed_query = model.encode(input)
        scores = cos_sim(embed_query, vectors)[0]           
        
        best_match = scores.argmax()
        best_score = scores[best_match].item()
        closest = railcard_types[best_match]

        if best_score >= 0.50:
            code = cards[closest]
            return closest, code
        else:
            return None, None
    
    return find_card_code(query, model, cards, embeddings)