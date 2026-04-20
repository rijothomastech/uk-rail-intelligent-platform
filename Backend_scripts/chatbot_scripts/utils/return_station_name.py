import json

def return_station_name(code):
    codes_path = "Backend_scripts\chatbot_scripts\Assets\codes.json"
    with open(codes_path, 'r') as f:
        stations = json.load(f)
        
    for key, value in stations.items():
        if value == code:
            return key.title()