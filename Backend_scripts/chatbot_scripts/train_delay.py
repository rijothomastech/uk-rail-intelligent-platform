'''
This file handles booking queries.

'''
from experta import *
import re
from .utils.datetime_reformat import dateTime_reformat

# BookingQuery class object builder
class DelayQuery:
    
    def __init__(self, action, info):
        self.action = action
        self.info = info

    missing_data = []
    
    # ==== Class Functions ==== #
    
    # extract query function
    def extract_query(self, user_msg, confirmation, missing_data):
        
        booking_query = DelayQuery(self.action, self.info)
      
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
            
            if 'datetime' in user_msg['outcomes'][0]['entities']:
                if "value" in user_msg['outcomes'][0]['entities']['datetime'][0]:
                    dateTime_out = user_msg['outcomes'][0]['entities']['datetime'][0]['value']
                    set_vals_dt(self.info["month_out"], self.info["day_out"], self.info["time_out"], missing_data, dateTime_out, "out")
                elif "from" in user_msg['outcomes'][0]['entities']['datetime'][0]:
                    dateTime_out = user_msg['outcomes'][0]['entities']['datetime'][0]['from']['value']
                    set_vals_dt(self.info["month_out"], self.info["day_out"], self.info["time_out"], missing_data, dateTime_out, "out")
                elif "to" in user_msg['outcomes'][0]['entities']['datetime'][0]:
                    dateTime_out = user_msg['outcomes'][0]['entities']['datetime'][0]['to']['value']
                    set_vals_dt(self.info["month_out"], self.info["day_out"], self.info["time_out"], missing_data, dateTime_out, "out")
            else:
                missing_data.append("Could you please enter the planned train departure time?")
                
        # get origin
        def train_origin(user_msg):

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

        # get destination
        def train_destination(user_msg):
            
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

        def current_delay(user_msg):
    
            # asks the user how much their train is currently delayed by.
            if "delay_duration" in user_msg['outcomes'][0]['entities']:
                if 'value' in user_msg['outcomes'][0]['entities']['delay_duration'][0]:
                    delay = user_msg['outcomes'][0]['entities']["delay_duration"][0]["value"]
                    current_delay = re.findall(r'\d+', delay)
                    try:
                        current_delay = int("".join(current_delay))
                        self.info["current_delay"] = current_delay
                    except:
                        current_delay = int(current_delay[0]) 
                        self.info["current_delay"] = current_delay    
            elif "duration" in user_msg['outcomes'][0]['entities']:
                if 'value' in user_msg['outcomes'][0]['entities']['duration'][0]['normalized']:
                    delay = user_msg['outcomes'][0]['entities']['duration'][0]['normalized']["value"]
                    current_delay = delay/60
                    self.info["current_delay"] = current_delay
            elif 'number' in user_msg['outcomes'][0]['entities']:
                if 'value' in user_msg['outcomes'][0]['entities']['number'][0]:
                    current_delay = user_msg['outcomes'][0]['entities']['number'][0]["value"]
                    self.info["current_delay"] = current_delay
            else:
                missing_data.append("If available, please enter your current delay in minutes. Otherwise, enter 0:")
            
        # get current station
        def current_station(user_msg):
            # asks the user for their current station.
            if self.info["origin"] != None and self.info["destination"] != None: 
                if "location" in user_msg['outcomes'][0]['entities']:
                    current = user_msg['outcomes'][0]['entities']['location'][0]["value"]
                    if current == self.info["destination"]:
                        missing_data.append("Can you enter your current or previous station?")
                    else:
                        self.info["current_station"] = current
                else:
                    missing_data.append("Can you enter your current or previous station?")
        
        # calling functions depending on session state
        if self.info["day_out"] == None:
            train_datetime_out(user_msg)
        if self.info["origin"] == None:
            train_origin(user_msg)
        if self.info["destination"] == None:
            train_destination(user_msg)
        if self.info["current_station"] == None:
                current_station(user_msg)
        if self.info["current_delay"] == None:
            current_delay(user_msg)
        missing_data.append("Let me look into that delay for you. This might take a few moments.")
        return missing_data, self.__dict__         