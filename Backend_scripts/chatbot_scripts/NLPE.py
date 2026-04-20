'''
This deals with the connection to Wit.ai to handle the NLP
'''

from wit import Wit 
import json

# Establish Wit.ai path and client
def establish_client():
    
    t_path = "Backend_scripts\chatbot_scripts\env\envs.json"
    with open(t_path) as f:
        t = json.load(f)
    access_token = t["token"]
    client = Wit(token=access_token)
    return client