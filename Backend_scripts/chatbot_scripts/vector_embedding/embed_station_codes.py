'''
This is a file used to perform vector embeddings for station info in order
that cosine search can be performed.
'''

import json
from sentence_transformers import SentenceTransformer

with open("Backend_scripts\chatbot_scripts\Assets\codes.json", "r") as f:
    data = json.load(f)

station_list = list(data.keys())
model = SentenceTransformer('all-MiniLM-L6-v2')
vectors = model.encode(station_list)
station_embeddings = {station: vector.tolist() for station, vector in zip(station_list, vectors)}

with open("Backend_scripts\chatbot_scripts\Assets\station_embeddings.json", "w") as g:
    json.dump(station_embeddings, g)

print("FINISHED")