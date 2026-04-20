'''
This is a file used to perform vector embeddings for station info in order
that cosine search can be performed.
'''

import json
from sentence_transformers import SentenceTransformer

with open("Backend_scripts\chatbot_scripts\Assets\cards.json", "r") as f:
    data = json.load(f)

railcard_types = list(data.keys())
model = SentenceTransformer('all-MiniLM-L6-v2')
vectors = model.encode(railcard_types)
railcard_embeddings = {card: vector.tolist() for card, vector in zip(railcard_types, vectors)}

with open("Backend_scripts\chatbot_scripts\Assets\card_embeddings.json", "w") as g:
    json.dump(railcard_embeddings, g)

print("FINISHED")