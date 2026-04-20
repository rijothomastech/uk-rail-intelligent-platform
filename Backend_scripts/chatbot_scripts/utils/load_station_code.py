'''
This replaces the station name with the most similar station code for a more effective ticket search. 
A BERT transformer was used to encode station names in "embed_station_codes.py" and similarity search is
conducted using cosine-similarity.

'''
import json
import os
from sentence_transformers import SentenceTransformer
from sentence_transformers.util import cos_sim

def return_station_code(query):
    
    model = SentenceTransformer('all-MiniLM-L6-v2')
    
    # PATHS FOR UNIT TESTING
    # current_dir = os.path.dirname(__file__)
    # codes_path = os.path.join(current_dir, '..', 'Assets', 'codes.json')
    # codes_path = os.path.abspath(codes_path)
    # embeddings_path = os.path.join(current_dir, '..', 'Assets', 'station_embeddings.json')
    # embeddings_path = os.path.abspath(embeddings_path)
    
    codes_path = "Backend_scripts\chatbot_scripts\Assets\codes.json"
    with open(codes_path) as f:
        codes = json.load(f)
    
    embeddings_path = "Backend_scripts\chatbot_scripts\Assets\station_embeddings.json"
    with open(embeddings_path) as g:
        embeddings = json.load(g)
        
    def find_station_code(input, model, codes, embeddings):
        
        station = input.lower()
        station = station.title()
        
        station_list = list(codes.keys())
        vectors = list(embeddings.values())
          
        embed_query = model.encode(input)
        scores = cos_sim(embed_query, vectors)[0]           
        
        best_match = scores.argmax()
        best_score = scores[best_match].item()
        closest = station_list[best_match]
        
        if best_score >= 0.60:
            code = codes[closest]
            return code
        else:
            return input
        
    if isinstance(query, str):
        query = find_station_code(query, model, codes, embeddings)
    if isinstance(query, dict): 
        if "origin" in query["info"].keys():
            query["info"]["origin_code"] = find_station_code(query["info"]["origin"], model, codes, embeddings)
        if "destination" in query["info"].keys():
            query["info"]["destination_code"] = find_station_code(query["info"]["destination"], model, codes, embeddings)
        if "current_station" in query["info"].keys():
            query["info"]["current_station_code"] = find_station_code(query["info"]["current_station"], model, codes, embeddings)
        
    return query