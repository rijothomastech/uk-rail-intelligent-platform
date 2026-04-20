'''
This file is the principle chatbot reasoning engine that deals with the
user intent returned from the Wit.ai model.
'''
from experta import *
from datetime import datetime
from ..chatbot_scripts.booking import BookingQuery
from ..chatbot_scripts.train_delay import DelayQuery
from ..chatbot_scripts.operational_events import OperationalEvent, Event

class Intention(Fact):
    "Thanks, greeting, booking, train_delay, operational_event and goodbye"

class ChatBot(KnowledgeEngine):
    
    def __init__(self, user_msg, admin, session_state, confirmation):
        super().__init__()
        self.user_msg = user_msg
        self.admin = admin
        self.response = {}
        self.session_state = session_state
        self.confirmation = confirmation
        self.subengine_fired_rules = set()
        self.subengine_final_response = set()
    
    @Rule(Intention(action="greeting"))
    def greeting(self):
        self.response = "Hey! How's it going? Want to ask me something?"
        
    @Rule(Intention(action="thanks"))
    def thanks(self):
        self.response = "My pleasure!"
    
    @Rule(Intention(action="booking"))
    def booking(self):        

        if self.session_state["action"] == None:
            self.session_state["action"] = "booking"
            
        if len(self.session_state["info"]) == 0:
            self.session_state["info"]["month_out"] = None
            self.session_state["info"]["day_out"] = None
            self.session_state["info"]["time_out"] = None
            self.session_state["info"]["month_ret"] = None
            self.session_state["info"]["day_ret"] = None
            self.session_state["info"]["time_ret"] = None
            self.session_state["info"]["origin"] = None
            self.session_state["info"]["destination"] = None
            self.session_state["info"]["ticket"] = None
            self.session_state["info"]["adults"] = None
            self.session_state["info"]["children"] = None
            self.session_state["info"]["railcard"] = None
            self.session_state["info"]["card_code"] = None
            
        missing_list, dict_obj = BookingQuery(self.session_state["action"], 
                                self.session_state["info"]).extract_query(self.user_msg, 
                                                                        self.confirmation, 
                                                                        missing_data=[])
        self.confirmation = None
        self.session_state = dict_obj            
        self.response = missing_list
                
    @Rule(Intention(action="train_delay"))
    def delay(self):
    
        if self.session_state["action"] == None:
            self.session_state["action"] = "train_delay"
            
        if len(self.session_state["info"]) == 0:
            self.session_state["info"]["month_out"] = None
            self.session_state["info"]["day_out"] = None
            self.session_state["info"]["time_out"] = None
            self.session_state["info"]["origin"] = None
            self.session_state["info"]["destination"] = None
            self.session_state["info"]["current_station"] = None
            self.session_state["info"]["current_delay"] = None
               
        missing_list, dict_obj = DelayQuery(self.session_state["action"], 
                                self.session_state["info"]).extract_query(self.user_msg,
                                                                    self.confirmation,           
                                                                    missing_data=[])
        self.confirmation = None
        self.session_state = dict_obj            
        self.response = missing_list
            
    @Rule(Intention(action="operational_event"))
    def contingency(self):
        
        # if they have a token available then get this,
        if self.admin == True:
            # if not, redirect the user to staff login as authorisation is required.
            
            if self.session_state["action"] == None:
                self.session_state["action"] = "operational_event"
            
            if len(self.session_state["info"]) == 0:
                self.session_state["info"]["event"] = None
                self.session_state["info"]["location"] = None
                self.session_state["info"]["time"] = datetime.now()
                self.session_state["info"]["current_delay"] = None
                self.session_state["fired_rules"] = []
                self.session_state["final_response"] = []
                self.session_state["amended_trains"] = []
                self.session_state["cancelled_trains"] = []
                
            op_engine = OperationalEvent({},"",[])

            # set engine state
            op_engine.session_state = self.session_state
            op_engine.user_msg = self.user_msg
                    
            # declare intention and run engine
            op_engine.declare(Event(location=self.session_state["info"]["location"],
                                            event=self.session_state["info"]["event"],
                                            current_delay=self.session_state["info"]["current_delay"]))
            
            op_engine.run()
            
            self.session_state = op_engine.session_state          
            self.response = op_engine.missing_data
        else:
            self.response = "Sorry, only operational staff can access contingency plan information.\n\nPlease login via the dropdown menu to access this function.\n\nOtherwise, is there anything else I can help you with?"

    @Rule(Intention(action="goodbye"))
    def goodbye(self):
        self.response = "I hope you found me helpful today! Come back soon!"
        self.session_state = {}
