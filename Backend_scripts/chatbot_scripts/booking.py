'''
This file handles booking queries.

'''
from experta import *
from .utils.find_railcard import return_railcard_code
from .utils.datetime_reformat import dateTime_reformat

# BookingQuery class object builder
class BookingQuery:
    
    def __init__(self, action, info):
        self.action = action
        self.info = info

    missing_data = []
    
    # ==== Class Functions ==== #
    
    # extract query function
    def extract_query(self, user_msg, confirmation, missing_data):
        
        booking_query = BookingQuery(self.action, self.info)
      
        # to reformat the user entry into a usable dateTime format
        def set_vals_dt(month, day, time, missing_data, dateTime_out, journey_type):
            
            month, day, time, missing_data = dateTime_reformat(booking_query, dateTime_out, journey_type=journey_type, missing_data=missing_data)
            if journey_type == "out":
                self.info["month_out"] = month
                self.info["day_out"] = day
                self.info["time_out"] = time
            elif journey_type == "return":
                self.info["month_ret"] = month
                self.info["day_ret"] = day
                self.info["time_ret"] = time
            missing_data = missing_data
        
        # get outgoing train time
        def train_datetime_out(user_msg): 
            
            try:
                if 'datetime' in user_msg['outcomes'][0]['entities']:
                    if "value" in user_msg['outcomes'][0]['entities']['datetime'][0]:
                        dateTime_out = user_msg['outcomes'][0]['entities']['datetime'][0]['value']
                        set_vals_dt(self.info["month_out"], self.info["day_out"], self.info["time_out"], missing_data, dateTime_out, "out")
                    elif "from" in user_msg['outcomes'][0]['entities']['datetime'][0]:
                        dateTime_out = user_msg['outcomes'][0]['entities']['datetime'][0]['from']['value']
                        set_vals_dt(self.info["month_out"], self.info["day_out"], self.info["time_out"], missing_data, dateTime_out, "out")
                else:
                    missing_data.append("Could you please enter the train departure day, month and time?")
            except:
                missing_data.append("Could you please enter the train departure day, month and time?")
            
        # get return train time 
        def train_datetime_return(user_msg):
            
            def return_null():
                self.info["month_ret"] = None
                self.info["day_ret"] = None
                self.info["time_ret"] = None
            try:
                if 'datetime' in user_msg['outcomes'][0]['entities']:
                    if len(user_msg['outcomes'][0]['entities']['datetime']) > 1:
                        if "value" in user_msg['outcomes'][0]['entities']['datetime'][1]:
                            dateTime_return = user_msg['outcomes'][0]['entities']['datetime'][1]["value"]
                            set_vals_dt(self.info["month_ret"], self.info["day_ret"], self.info["time_ret"], missing_data, dateTime_return, "return")
                        elif "to" in user_msg['outcomes'][0]['entities']['datetime'][1]:
                            dateTime_return = user_msg['outcomes'][0]['entities']['datetime'][1]['to']['value']
                            set_vals_dt(self.info["month_ret"], self.info["day_ret"], self.info["time_ret"], missing_data, dateTime_return, "return")
                    else:
                        return_null()
                else:
                    return_null()
            except:
                return_null()
            
        # add a return ticket when no prior return info is given
        def add_return(user_msg):
            
            try:
                if 'datetime' in user_msg['outcomes'][0]['entities']:
                    if "value" in user_msg['outcomes'][0]['entities']['datetime'][0]:
                        dateTime_return = user_msg['outcomes'][0]['entities']['datetime'][0]['value']
                        set_vals_dt(self.info["month_ret"], self.info["day_ret"], self.info["time_ret"], missing_data, dateTime_return, "return")
                    elif "to" in user_msg['outcomes'][0]['entities']['datetime'][0]:
                        dateTime_return = user_msg['outcomes'][0]['entities']['datetime'][0]['to']['value']
                        set_vals_dt(self.info["month_ret"], self.info["day_ret"], self.info["time_ret"], missing_data, dateTime_return, "return")
                else:
                    missing_data.append("Please enter your return journey month, date and time:")
            except:
                missing_data.append("Please enter your return journey month, date and time:")
            
        # subsystem to get origin
        def train_origin(user_msg):

            try:
                if "location" in user_msg['outcomes'][0]['entities']:
                    if "from" in user_msg['outcomes'][0]['entities']:
                        if "value" in user_msg['outcomes'][0]['entities']['location'][0]:
                            origin = user_msg['outcomes'][0]['entities']['location'][0]["value"]
                            self.info["origin"] = origin
                        else:
                            missing_data.insert(0, "Sorry, I didn't understand that. Can you re-enter your departure station?")
                    else:
                        missing_data.append("Where are you travelling from?")
                else:
                    missing_data.append("Where are you travelling from?")
            except:
                missing_data.append("Where are you travelling from?")

        # subsystem to get destination
        def train_destination(user_msg):
            
            try:
                if "location" in user_msg['outcomes'][0]['entities']:
                    if "to" in user_msg['outcomes'][0]['entities']:
                        if len(user_msg['outcomes'][0]['entities']['location']) > 1:
                            dest = user_msg['outcomes'][0]['entities']['location'][1]["value"]
                            self.info["destination"] = dest
                        elif "value" in user_msg['outcomes'][0]['entities']['location'][0]:
                            dest = user_msg['outcomes'][0]['entities']['location'][0]["value"]
                            if dest != self.info["origin"]:
                                self.info["destination"] = dest
                            else:
                                missing_data.insert(0, "Sorry, I didn't understand that. Can you re-enter your destination station?")
                    else:
                        missing_data.append("Where are you travelling to?")
                else:
                    missing_data.append("Where are you travelling to?")
            except:
                missing_data.append("Where are you travelling to?")
        
        # find ticket type            
        def ticket_type(user_msg):
            
            try:
                if 'single_ticket' in user_msg['outcomes'][0]['entities']:
                    self.info["ticket"] = 'single'
                elif "open_return" in user_msg['outcomes'][0]['entities']:              
                    self.info["ticket"] = "open return"
                elif "off_peak" in user_msg['outcomes'][0]['entities']:
                    self.info["ticket"] = "off peak return"            
                elif 'return_ticket' in user_msg['outcomes'][0]['entities']:
                    self.info["ticket"] = 'return'
                    if self.info["day_ret"] == None:
                        add_return(user_msg)
                else:
                    missing_data.append("Do you want a single or return ticket?")
            except:
                missing_data.append("Do you want a single or return ticket?")
        
        # get the number of passngers (adults and children)
        def passengers(user_msg):
            
            try:
                if "no_adults" in user_msg['outcomes'][0]['entities']:
                    adults = user_msg['outcomes'][0]['entities']['no_adults'][0]['value']
                    self.info["adults"] = adults
                    if "no_children" in user_msg['outcomes'][0]['entities']:
                        children = user_msg['outcomes'][0]['entities']['no_children'][0]['value']
                        self.info["children"] = children
                else:
                    missing_data.append("How many adults and children are travelling?")
            except:
                missing_data.append("How many adults and children are travelling?")
        
        # get railcard type
        def railcard_type(user_msg, confirmation):
            
            try:
                if "railcard" in user_msg['outcomes'][0]['entities']:
                    if user_msg['outcomes'][0]['entities']["railcard"][0]["value"] == "no_railcard":
                       self.info["railcard"] = None
                    else: 
                        text = user_msg['_text']
                        card, card_code = return_railcard_code(text)
                        if card == None:
                            missing_data.append("I didn't recognise that railcard! Please enter it again.")
                        else:
                            self.info["railcard"] = card
                            self.info["card_code"] = card_code
                elif confirmation == True:
                    missing_data.append("Please enter your railcard:")
                elif confirmation == False:
                    self.info["railcard"] = None
                else:
                    missing_data.append("Would you like to add a railcard?")
            except:
                missing_data.append("Would you like to add a railcard?")

        # calling functions depending on session state
        if self.info["day_out"] == None:
            train_datetime_out(user_msg)
        if self.info["day_ret"] == None:
            train_datetime_return(user_msg)
        if self.info["origin"] == None:
            train_origin(user_msg)
        if self.info["destination"] == None:
            train_destination(user_msg)
        if self.info["ticket"] == None:
            ticket_type(user_msg)
        if self.info["ticket"] == "return" and self.info["day_ret"] == None:
            add_return(user_msg)
        if self.info["adults"] == None:
            passengers(user_msg)
        if self.info["railcard"] == None:
            railcard_type(user_msg, confirmation)
        missing_data.append("Let me look for those tickets for you. This might take a few moments.")
        return missing_data, self.__dict__