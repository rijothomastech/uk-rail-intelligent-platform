import json
import os

def find_operator_site(operator):
    
    # PATHS FOR UNIT TESTING
    # current_dir = os.path.dirname(__file__)
    # operators_path = os.path.join(current_dir, '..', 'Assets', 'operators.json')
    # operators_path = os.path.abspath(operators_path)
    
    operators_path = "Backend_scripts\chatbot_scripts\Assets\operators.json"
    with open(operators_path, 'r') as f:
        operators = json.load(f)
    
    for op in operators['train_operators']:
        if op["name"] == operator:
            return op["ticket_purchase"]
    return "No link to ticket website found..."