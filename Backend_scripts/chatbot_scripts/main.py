'''
Main Chatbot file - context/connection handler
This file holds the chatbot logic and calls the other chatbot modules to run the chatbot.

'''
from ..chatbot_scripts.NLPE import establish_client
from ..chatbot_scripts.REngine import ChatBot, Intention
from .utils.load_station_code import return_station_code
from ..chatbot_scripts.feed_access import extract_journey
from .utils.output_ticket import print_formatted
from .utils.ticket_websites import find_operator_site
from ..chatbot_scripts.journey_predict import predict_journey
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import Optional

# Establish NLPE client from WIT model
client = establish_client()

# Make FastAPI instance and other setup
app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    # allow_origins=["http://localhost:5173"],
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# typing for the POST body
class UserInput(BaseModel):
    message: str
    user_id: str
    admin: Optional[bool] = None

# dict to track session and websocket connection
session_tracker = {}
connections = {}

# establish websocket connection
@app.websocket("/ws/{client_id}")
async def websocket_connection(websocket: WebSocket, client_id: str):
    await websocket.accept()
    connections[client_id] = websocket
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        del connections[client_id]

# API to handle chatbot functions
@app.post("/chat")
async def chatbot(user_input: UserInput):
    
    # get uid
    uid = user_input.user_id
    # get admin privileges
    user_admin = user_input.admin
    # extract entities etc from user_msg using WIT
    user_msg = client.get_message(user_input.message)

    if uid not in connections:
        return JSONResponse(content={"error": "WebSocket not connected"}, status_code=400)
    
    # connect to websocket
    websocket = connections[uid]
    act = ""
    def create_session_state():
        session_tracker[uid] = {
            "action" : None,
            "info" : {}
        }
        return session_tracker[uid]
    
    async def check_for_negation(act):
                
        if 'intent' in user_msg['outcomes'][0]['entities']:
            act = user_msg['outcomes'][0]['entities']['intent'][0]["value"]
            if act == "negation":
                await websocket.send_json("I hope you found me helpful today! Come back soon!")
            return act
       
    # check the user doesn't already have a session uid
    if uid in session_tracker.keys():
        session_state = session_tracker.get(uid)
        
        # if they have a uid but their session state is empty then:
        if len(session_state) == 0:
            session_state = create_session_state()
            act = await check_for_negation(act)
            
        # else if they have a uid in session state and the action is given
        elif session_state["action"] != None:
            act = session_state["action"]
        # otherwise find the action
        else:
            if 'intent' in user_msg['outcomes'][0]['entities']:
                act = user_msg['outcomes'][0]['entities']['intent'][0]["value"]
            else:
                await websocket.send_json("Sorry, I'm not sure what service you are asking for. Please try again...")
    # if they don't have a uid in session tracker create a session state anyway and check for negation
    else:
        session_state = create_session_state()
        act = await check_for_negation(act)
        if 'intent' in user_msg['outcomes'][0]['entities']:
                act = user_msg['outcomes'][0]['entities']['intent'][0]["value"]
        else:
            await websocket.send_json("Sorry, I'm not sure what service you are asking for. Please try again...")

    # once negation has be checked for as part of session state - i.e. the user wants to leave the chat, 
    # negation and confirmation can be checked and assigned to confirmation which is passed to self.confirmation in engine
    if 'negation' in user_msg['outcomes'][0]['entities']:
        confirmation = False
    elif 'confirmation' in user_msg['outcomes'][0]['entities']:
        confirmation = True
    else:
        confirmation = None
        
    
    # initiate engine
    engine = ChatBot("","",{},None)
    engine.reset()

    if "intent" in user_msg['outcomes'][0]['entities'] and 'exit_transaction' in user_msg['outcomes'][0]['entities']['intent'][0]["value"]:
        await websocket.send_json("Action aborted!")
        await websocket.send_json("Hi! I'm Cheep. How can I help you?")
        session_tracker[uid] = {}
        engine.reset()
    else:
        # set engine state
        engine.user_msg = user_msg
        engine.admin = user_admin
        engine.session_state = session_state
        engine.confirmation = confirmation
        
        # declare intention and run engine
        engine.declare(Intention(action=act))
        engine.run()
        
        session_tracker[uid] =  engine.session_state

        # if a list is returned from the engine take the first item in the list to add to chat
        if isinstance(engine.response, list):
            await websocket.send_json(engine.response[0])
            
            # if the engine response is final element of booking query list then search for tickets.
            if engine.response[0] == "Let me look for those tickets for you. This might take a few moments.":
                searching = "...searching for ticket now..."
                await websocket.send_json(searching)
                try:
                    # find the station codes and add to query as origin_code and destination_code
                    query = return_station_code(session_tracker[uid])
                    # search for tickets with National Rail datafeed 3 times
                    for i in range(3):
                        journey_info = extract_journey(query)
                        if len(journey_info) != 0:
                            break
                    ticket = journey_info
                    operator_link = find_operator_site(journey_info['outward']['operator'])
                    
                    await websocket.send_json(ticket)
                    # await websocket.send_json("Link to operating company website: ")
                    if isinstance(operator_link, str):
                        await websocket.send_json({"LINK": operator_link})
                    elif isinstance(operator_link, list):
                        for link in operator_link:
                            await websocket.send_json({"LINK": link})
                    await websocket.send_json("Is there anything else I can help you with?")
                    # resets states
                    engine.session_state = {}
                    session_tracker[uid] = {}
                except:
                    await websocket.send_json("Oops, something went wrong. Please try the query again.")
                    engine.session_state = {}
                    session_tracker[uid] = {}

            if engine.response[0] == "Let me look into that delay for you. This might take a few moments.":
                calculating = "...calculating delay now..."
                await websocket.send_json(calculating)
                
                try:
                    # find the station codes and add to query as origin_code and destination_code
                    query = return_station_code(session_tracker[uid])
                    # delay prediction call
                    prediction = predict_journey(query)              
                    await websocket.send_json(prediction)
                    await websocket.send_json("Is there anything else I can help you with?")
                    # resets states
                    engine.session_state = {}
                    session_tracker[uid] = {}
                except:
                    await websocket.send_json("Oops, something went wrong. Please try the query again.")
                    engine.session_state = {}
                    session_tracker[uid] = {}
        elif isinstance(engine.response, str):
            # for string responses
            await websocket.send_json(engine.response)
        elif isinstance(engine.response, dict):
            if len(engine.response) == 0:
                pass
        else:
            # if the reasoning engine doesn't understand
            await websocket.send_json("Sorry, I'm not sure what you were asking. Please try again!")