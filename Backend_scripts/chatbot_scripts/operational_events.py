'''
Operational events sub-engine to retrieve contingency plans for 
operational staff
'''

from experta import *
from datetime import time
from .utils.weather import get_weather
from .utils.load_station_code import return_station_code
from .utils.return_station_name import return_station_name
import re
import requests
from requests.auth import HTTPBasicAuth
from dotenv import load_dotenv
import os
from datetime import datetime
load_dotenv(dotenv_path='Backend_scripts\chatbot_scripts\.env')
URL = os.getenv("URL_CONTINGENCY")

class Event(Fact):pass
class RouteSummary(Fact):pass
class GoldenServices(Fact):
    "are any golden services?"
    pass
class InformChelmsfordSupervisor(Fact):
    "yes?"
    pass
class BlockageType(Fact):
    "partial or full?"
    pass
class TimetableAction(Fact):
    "amend or cancel?"
    pass
class AmendTimetableAction(Fact):
    "amends as per rules"
    pass
class CancelTimetableAction(Fact):
    "cancels as per rules"
    pass
class SpecialStopOrders(Fact):
    "Do any special stop order need to be sent?"
    pass
class UnitShortages(Fact):
    "Will there be any unit shortages?"
    pass
class StablingRequirements(Fact):
    "Are there any stabling requirements?"
    pass
class HoldConnections(Fact):
    "yes?"
    pass
class InformControl(Fact):
    "yes?"
    pass
class AlternativeTransport(Fact):
    "yes?"
    pass
class InformCaterers(Fact):
    "Yes?"
    pass
class DeclareCLS2(Fact):
    "Yes?"
    pass
class WeatherEvent(Fact): pass
class FinalResponse(Fact): pass
 
class OperationalEvent(KnowledgeEngine):
    
    def __init__(self, session_state, user_msg, missing_data):
        super().__init__()
        self.session_state = session_state # chat session state
        self.user_msg = user_msg # user input
        self.missing_data = missing_data # questions or info sent back to the chat
    
    # Function to make API call and recieve info from /contingency-plan-api endpoint
    # returns response and response status
    def make_request(self, request_type):
        
        location = self.session_state["info"]["location"]
        type = self.session_state["info"]["event"]
        dateTime = self.session_state["info"]["time"]
        time = f"{dateTime.hour}:{dateTime.minute}"
        
        if self.session_state["info"]["current_delay"] != None:
            delay = int(self.session_state["info"]["current_delay"])
        else:
            delay = 0
            
        request_body = {"location": location,  
                            "type": type,  
                            "time": time,  
                            "expected_delay_minutes": delay,  
                            "service_type": request_type}
        
        headers = {"Content-Type": "application/json; charset=utf-8"}
        response = requests.post(URL, json=request_body, headers=headers)
        status = response.status_code
        resp = response.json()
        return resp, status
    
    # ==== This section handles location and knock-on effects ==== #
    
    @Rule(Event(location=None), salience=17)
    def handle_location(self):
        
        line = []
        
        if 'location' in self.user_msg['outcomes'][0]['entities']:
            for i in range(len(self.user_msg['outcomes'][0]['entities']["location"])):
                if "value" in self.user_msg['outcomes'][0]['entities']["location"][i]:
                    code = return_station_code(self.user_msg['outcomes'][0]['entities']["location"][i]["value"])
                    station = return_station_name(code)
                    line.append(station)
            self.session_state["info"]["location"] = line
            self.session_state["fired_rules"].append("handle_location")
            self.declare(Event(event=self.session_state["info"]["event"]))
        else:
            self.missing_data.append("Please can you tell me which stations the event is between?")
            self.halt()
    
    # ==== This section handles blockage type and knock-on effects ==== #
    
    @Rule(Event(event=None), salience=16)
    def handle_blockage(self):
        
        if 'partial_blockage' in self.user_msg['outcomes'][0]['entities']:
            self.session_state["info"]["event"] = "Partial"
            self.session_state["fired_rules"].append("handle_blockage")
            self.declare(BlockageType(type="partial"))
            self.declare(Event(engine_type=self.session_state["info"]["current_delay"]))
        elif 'full_blockage' in self.user_msg['outcomes'][0]['entities']:
            self.session_state["info"]["event"] = "Full"
            self.session_state["fired_rules"].append("handle_blockage")
            self.declare(BlockageType(type="full"))
            self.declare(Event(engine_type=self.session_state["info"]["current_delay"]))
        else:
            self.missing_data.append("Is the line blockage partial or full?")
            self.halt()
    
    @Rule(BlockageType(type="partial"), salience=15)
    def partial_blockage(self):
        self.session_state["fired_rules"].append("partial_blockage")
        self.declare(TimetableAction(action="amend"))
        
    @Rule(BlockageType(type="full"), salience=15)
    def full_blockage(self):
        self.session_state["fired_rules"].append("full_blockage")
        self.declare(TimetableAction(action="cancel"))
    
    # This Rule deals with timetable amendments due to partial line blockage
    @Rule(TimetableAction(action="amend"), salience=14)
    def amend_timetable(self):
        
        self.session_state["fired_rules"].append("amend_timetable")
    
        request_type = "amended_services"
        response, status = self.make_request(request_type)
        
        if status == 404:
            self.session_state["final_response"].append("\nNO TIMETABLE AMENDMENTS WERE FOUND.")
        elif status == 200:
            
            self.session_state["final_response"].append(f"\nAFFECTED LINE SECTION:: {response['contingency_code']} - {response['affected_section']}")
            
            cancelled_services = []
            cancelled_HCS = []
            amended_HCS = []
            amended_services_AM = []
            amended_services_PM = []
            amended_services_OFF_PEAK = []
            
            # cancelled services
            if "cancelled_trains" in response.keys():
                C_IDS = set()
                for i in response["cancelled_trains"]:
                    if i["cif_headcode"] not in C_IDS:
                        C_IDS.add(i["cif_headcode"])
                        canc = "Train UID: " + i["train_uid"] + ". Arriving at " + i["arrival_time"] +".\n"
                        cancelled_services.append(canc)
                        cancelled_HCS.append(i["cif_headcode"])
                c = ''.join(cancelled_services)
                self.session_state["final_response"].append(f"\nCANCELLED SERVICES: {c}")
            
            # different amended service types
            if "amended_services" in response.keys():
                if "AM_PEAK" in response["amended_services"].keys():
                    AM_IDS = set()
                    for i in response["amended_services"]["AM_PEAK"]:
                        if i["signalling_id"] not in AM_IDS:
                            AM_IDS.add(i["signalling_id"])
                            am = "Train UID: " + i["train_uid"] + ". Signalling ID: " + i["signalling_id"] +". Arriving at: "+ i["arrival_time"] + " at " + i["at"] + ".\n"
                            amended_services_AM.append(am)
                            amended_HCS.append(i["signalling_id"])
                    
                    c = ''.join(amended_services_AM)
                    if len(amended_services_AM) == 0:
                        self.session_state["final_response"].append(f"\nAMENDED AM PEAK SERVICES: NONE")
                    else:   
                        self.session_state["final_response"].append(f"\nAMENDED AM PEAK SERVICES:\n{c}")

                if "PM_PEAK" in response["amended_services"].keys():
                    PM_IDS = set()
                    for i in response["amended_services"]["PM_PEAK"]:
                        if i["signalling_id"] not in PM_IDS:
                            PM_IDS.add(i["signalling_id"])
                            pm = "Train UID: " + i["train_uid"] + ". Signalling ID: " + i["signalling_id"] +". Arriving at: "+ i["arrival_time"] + " at " + i["at"] + ".\n"
                            amended_services_PM.append(pm)
                            amended_HCS.append(i["signalling_id"])
                        
                    c = ''.join(amended_services_PM)
                    if len(amended_services_PM) == 0:
                        self.session_state["final_response"].append(f"\nAMENDED PM PEAK SERVICES: NONE")                    
                    else:  
                        self.session_state["final_response"].append(f"\nAMENDED PM PEAK SERVICES:\n{c}")

                if "OFF_PEAK" in response["amended_services"].keys():
                    OFF_IDS = set()
                    for i in response["amended_services"]["OFF_PEAK"]:
                        if i["signalling_id"] not in OFF_IDS:
                            OFF_IDS.add(i["signalling_id"])
                            off = "Train UID: " + i["train_uid"] + ". Signalling ID: " + i["signalling_id"] +". Arriving at: "+ i["arrival_time"] + " at " + i["at"] + ".\n"
                            amended_services_OFF_PEAK.append(off)
                            amended_HCS.append(i["signalling_id"])
                        
                    c = ''.join(amended_services_OFF_PEAK)
                    if len(amended_services_OFF_PEAK) == 0:
                        self.session_state["final_response"].append(f"\nAMENDED OFF PEAK SERVICES: NONE")                   
                    else:                      
                        self.session_state["final_response"].append(f"\nAMENDED OFF PEAK SERVICES:\n{c}")
            
            # Should the Chelmsford supervisor be informed?
            if len(cancelled_HCS) != None:
                self.session_state["info"]["cancelled_trains"] = cancelled_HCS
                for hc in self.session_state["info"]["cancelled_trains"]:
                    if hc == "1N43" or hc == "1F30" or hc == "2F66":
                        self.declare(InformChelmsfordSupervisor(action="yes"))
                        
            if len(amended_HCS) != None:
                self.session_state["info"]["amended_trains"] = amended_HCS
                for hc in self.session_state["info"]["amended_trains"]:
                    if hc == "1N43" or hc == "1F30" or hc == "2F66":
                        self.declare(InformChelmsfordSupervisor(action="yes"))
            
            # knock-on effects
            self.declare(RouteSummary(action="yes"))
            self.declare(GoldenServices(action="yes"))
            self.declare(UnitShortages(action="yes"))
        else:
            print(F"Error: failed to retrieve amended services...")
    
    # This Rule deals with timetable amendments due to full line blockage
    @Rule(TimetableAction(action="cancel"), salience=14)
    def cancel_timetable(self):
                
        self.session_state["fired_rules"].append("cancel_timetable")

        request_type = "amended_services"
        response, status = self.make_request(request_type)
        
        if status == 404:
            self.session_state["final_response"].append("\nNO TIMETABLE AMENDMENTS WERE FOUND.")
        elif status == 200:
            
            self.session_state["final_response"].append(f"\nAFFECTED LINE SECTION: {response['contingency_code']} - {response['affected_section']}.")
            
            cancelled_services = []
            cancelled_HCS = []
            amended_HCS = []
            amended_services_AM = []
            amended_services_PM = []
            amended_services_OFF_PEAK = []
            
            # cancelled services
            if "cancelled_trains" in response.keys():
                C_IDS = set()
                for i in response["cancelled_trains"]:
                    if i["cif_headcode"] not in C_IDS:
                        C_IDS.add(i["cif_headcode"])
                        canc = "Train UID: " + i["train_uid"] + ". Arriving at " + i["arrival_time"] +".\n"
                        cancelled_services.append(canc)
                        cancelled_HCS.append(i["cif_headcode"])
                    
                c = ''.join(cancelled_services)
                if len(cancelled_services) == 0:
                    self.session_state["final_response"].append(f"\nCANCELLED SERVICES: NONE")
                else:
                    self.session_state["final_response"].append(f"\nCANCELLED SERVICES: {c}")
            
            # different amended service types
            if "amended_services" in response.keys():
                if "AM_PEAK" in response["amended_services"].keys():
                    AM_IDS = set()
                    for i in response["amended_services"]["AM_PEAK"]:
                        if i["signalling_id"] not in AM_IDS:
                            AM_IDS.add(i["signalling_id"])
                            am = "Train UID: " + i["train_uid"] + ". Signalling ID: " + i["signalling_id"] +". Arriving at: "+ i["arrival_time"] + " at " + i["at"] + ".\n"
                            amended_services_AM.append(am)
                            amended_HCS.append(i["signalling_id"])
                        
                    c = ''.join(amended_services_AM)
                    if len(amended_services_AM) == 0:
                        self.session_state["final_response"].append(f"\nAMENDED AM PEAK SERVICES: NONE")
                    else:   
                        self.session_state["final_response"].append(f"\nAMENDED AM PEAK SERVICES:\n{c}")

                if "PM_PEAK" in response["amended_services"].keys():
                    PM_IDS = set()
                    for i in response["amended_services"]["PM_PEAK"]:
                        if i["signalling_id"] not in PM_IDS:
                            PM_IDS.add(i["signalling_id"])
                            pm = "Train UID: " + i["train_uid"] + ". Signalling ID: " + i["signalling_id"] +". Arriving at: "+ i["arrival_time"] + " at " + i["at"] + ".\n"
                            amended_services_PM.append(pm)
                            amended_HCS.append(i["signalling_id"])
                            
                    c = ''.join(amended_services_PM)
                    if len(amended_services_PM) == 0:
                        self.session_state["final_response"].append(f"\nAMENDED PM PEAK SERVICES: NONE")                    
                    else:  
                        self.session_state["final_response"].append(f"\nAMENDED PM PEAK SERVICES:\n{c}")

                if "OFF_PEAK" in response["amended_services"].keys():
                    OFF_IDS = set()
                    for i in response["amended_services"]["OFF_PEAK"]:
                        if i["signalling_id"] not in OFF_IDS:
                            OFF_IDS.add(i["signalling_id"])
                            off = "Train UID: " + i["train_uid"] + ". Signalling ID: " + i["signalling_id"] +". Arriving at: "+ i["arrival_time"] + " at " + i["at"] + ".\n"
                            amended_services_OFF_PEAK.append(off)
                            amended_HCS.append(i["signalling_id"])
                            
                    c = ''.join(amended_services_OFF_PEAK)
                    if len(amended_services_OFF_PEAK) == 0:
                        self.session_state["final_response"].append(f"\nAMENDED OFF PEAK SERVICES: NONE")                   
                    else:                      
                        self.session_state["final_response"].append(f"\nAMENDED OFF PEAK SERVICES:\n{c}")           
            
            # Should the Chelmsford supervisor be informed?
            if len(cancelled_HCS) != None:
                self.session_state["info"]["cancelled_trains"] = cancelled_HCS
                for hc in self.session_state["info"]["cancelled_trains"]:
                    if hc == "1N43" or hc == "1F30" or hc == "2F66":
                        self.declare(InformChelmsfordSupervisor(action="yes"))
                        
            if len(amended_HCS) != None:
                self.session_state["info"]["amended_trains"] = amended_HCS
                for hc in self.session_state["info"]["amended_trains"]:
                    if hc == "1N43" or hc == "1F30" or hc == "2F66":
                        self.declare(InformChelmsfordSupervisor(action="yes"))    
            
            # knock-on effects
            self.declare(RouteSummary(action="yes"))
            self.declare(GoldenServices(action="yes"))
            self.declare(SpecialStopOrders(action="yes"))
            self.declare(UnitShortages(action="yes"))
            self.declare(StablingRequirements(action="yes"))
        
        else:
            print(F"Error: failed to retrieve cancelled and amended services...")      
    
    #Rule to extract route summary
    @Rule(RouteSummary(action="yes"), salience=13)
    def extract_route_summary(self):
        request_type = "running_as_booked"
        response, status = self.make_request(request_type)
        
        if status == 404:
            self.session_state["final_response"].append("\nNO ROUTE SUMMARY AVAILABLE.")
        elif status == 200:
            summaries = []
            if "route_summaries" in response["customer_message"]:
                routes = response['customer_message']['route_summaries']
                for k,v in routes.items():
                    s = f"\n{k} : {v}"
                    summaries.append(s)
                self.session_state["final_response"].append("\nCUSTOMER NOTICE:")
                self.session_state["final_response"].append(''.join(summaries))
                
            if "service_note" in response["customer_message"]:
                self.session_state["final_response"].append(f"\nSERVICE NOTE: {response['customer_message']['service_note']}.\n")
        else:
            print(F"Error: failed to retrieve route summary info...")
                
    # Rule dealing with golden services    
    @Rule(GoldenServices(action="yes"), salience=12)
    def inform_line_managers(self):
        
        request_type = "golden"
        response, status = self.make_request(request_type)
        golden_services_times = []
        golden_services = {}
        
        if status == 404:
            self.session_state["final_response"].append("\nNO GOLDEN SERVICES WERE FOUND.")
        elif status == 200:
            if "golden_services" in response.keys():
                self.session_state["final_response"].append("\nGOLDEN SERVICES:")
                for i in response["golden_services"]:
                    golden_services_times.append(i["detail"])
                    golden_services[i["detail"]] = i["item"]
                
                ordered_times = sorted(golden_services_times)
                for i in ordered_times:
                    if i in golden_services.keys():
                        self.session_state["final_response"].append(f"\nGOLDEN SERVICE: {i}, {golden_services[i]}.")                   
        else:
            print(F"Error: failed to retrieve golden services...")
    
    # Rule to inform Chelmsford supervisor
    @Rule(InformChelmsfordSupervisor(action="yes"), salience=11)
    def inform_chelmsford_supervisor(self):
        self.session_state["fired_rules"].append("inform_chelmsford_supervisor")
        self.session_state["final_response"].append(f"\nPLEASE INFORM THE CHELMSFORD SUPERVISOR as the following headcodes are affected by a {self.session_State['info']['event']} line blockage - 1N43, 1F30 and 2F66.\n")
    
    # Rule to dela with special stop orders
    @Rule(SpecialStopOrders(action="yes"), salience=10)
    def stop_orders(self):
        
        self.session_state["fired_rules"].append("stop_orders")
        request_type = "stop_orders"
        response, status = self.make_request(request_type)

        if status == 404:
            self.session_state["final_response"].append("\nNO SPECIAL STOP ORDERS WERE FOUND.")
        elif status == 200:
            
            orders = []
            self.session_state["final_response"].append(f"\n\nSPECIAL STOP ORDERS:")

            for i in response["stop_orders"]:
                o = "\nORDER: " + i["segment_1"] + ". " + i["segment_2"] + ".\n"
                orders.append(o)
            self.session_state["final_response"].append(''.join(orders))
        else:
            print(F"Error: failed to retrieve special stop orders...")
    
    # Rule dealing with unit shortages    
    @Rule(UnitShortages(action="yes"), salience=9) 
    def unit_shortages(self):
        
        self.session_state["fired_rules"].append("unit_shortages")
        request_type = "unit_shortages"
        response, status = self.make_request(request_type)
        
        if status == 404:
            self.session_state["final_response"].append("\nNO UNIT SHORTAGE DETAILS WERE FOUND.")
        elif status == 200:
            self.session_state["final_response"].append("\n\nUNIT SHORTAGE DETAILS:")
            shortages = []
            
            for i in response["unit_shortages"]:
                if i["unit_quantity"] != None:
                    s = "\nUNIT SHORTAGE AT: " + i["location"] + ". Quantity: " + i["unit_quantity"] + ". For service: " + i["service_call"] + ". Notes: " + i["note"] + ".\n"
                    shortages.append(s)
                    
            self.session_state["final_response"].append(''.join(shortages))
        else:
            print(F"Error: failed to retrieve unit shortage details...")

    # Rule dealing with stabling requirements   
    @Rule(StablingRequirements(action="yes"), salience=8)
    def train_stabling(self):
        
        self.session_state["fired_rules"].append("train_stabling")
        
        request_type = "stabling"
        response, status = self.make_request(request_type)
        
        if status == 404:
            self.session_state["final_response"].append("\nNO STABLING REQUIREMENTS WERE FOUND.")
        elif status == 200:
            stabling = []
            
            for i in response["stabling"]:
                s = "\nSTABLING REQUIREMENT: " + i["train_code"] + ": " + i["departure_time"] + ". Comprising: " + i["origin_destination"] + ". Notes: " + i["notes"] + ".\n"
                stabling.append(s)
            if len(stabling) > 0:
                self.session_state["final_response"].append("\n\nSTABLING REQUIREMENT DETAILS:")    
                self.session_state["final_response"].append(''.join(stabling))
        else:
            print(F"Error: failed to retrieve stabling requirements...")

    # Rule for informing control
    @Rule(InformControl(action="yes"), salience=7)
    def inform_control(self):
        self.session_state["fired_rules"].append("inform_control")
        self.session_state["final_response"].append("\nINFORM CONTROL:\nPlease inform control as some connections will be held for longer than the allotted time.\n")
    
    # === This section handles delay and knock-on effects === #
    
    @Rule(Event(current_delay=None), salience=6)
    def handle_current_delay(self):
        # if it is considered delay_duration
        if 'delay_duration' in self.user_msg['outcomes'][0]['entities']:
            if 'value' in self.user_msg['outcomes'][0]['entities']['delay_duration'][0]:
                d = self.user_msg['outcomes'][0]['entities']["delay_duration"][0]["value"]
                current_delay = re.findall(r'\d+', d)
                try:
                    current_delay = int("".join(current_delay))
                    self.session_state["info"]["current_delay"] = current_delay
                except:
                    current_delay = int(current_delay[0]) 
                    self.session_state["info"]["current_delay"] = current_delay                      

                # always need to see connectional info    
                self.declare(HoldConnections(action="yes"))
                
                # conditionals to determine whether delay time is sufficient to trigger CLS2, alt. transport
                if current_delay >= 30:
                    self.session_state["fired_rules"].append("handle_current_delay")
                    self.declare(DeclareCLS2(action="yes"))
                if current_delay >= 60:
                    self.session_state["fired_rules"].append("handle_current_delay")
                    self.declare(AlternativeTransport(action="organise"))
                
                # check weather conditions
                self.declare(WeatherEvent(action="trigger"))
            else:
                self.missing_data.append("What is the current line delay?")
                self.halt()
        # if it's considered a wit/duration
        elif 'duration' in self.user_msg['outcomes'][0]['entities']:
            if 'value' in self.user_msg['outcomes'][0]['entities']['duration'][0]['normalized']:
                d = self.user_msg['outcomes'][0]['entities']['duration'][0]['normalized']["value"]
                current_delay = d/60
                self.session_state["info"]["current_delay"] = current_delay

                self.declare(HoldConnections(action="yes"))
                
                if current_delay >= 30:
                    self.session_state["fired_rules"].append("handle_current_delay")
                    self.declare(DeclareCLS2(action="yes"))
                if current_delay >= 60:
                    self.session_state["fired_rules"].append("handle_current_delay")
                    self.declare(AlternativeTransport(action="organise"))
                self.declare(WeatherEvent(action="trigger"))
            else:
                self.missing_data.append("What is the current line delay?")
                self.halt()
        # If only a number is given (wit/number)
        elif 'number' in self.user_msg['outcomes'][0]['entities']:
            if 'value' in self.user_msg['outcomes'][0]['entities']['number'][0]:
                current_delay = self.user_msg['outcomes'][0]['entities']['number'][0]["value"]
                self.session_state["info"]["current_delay"] = current_delay

                self.declare(HoldConnections(action="yes"))
                
                if current_delay >= 30:
                    self.session_state["fired_rules"].append("handle_current_delay")
                    self.declare(DeclareCLS2(action="yes"))
                if current_delay >= 60:
                    self.session_state["fired_rules"].append("handle_current_delay")
                    self.declare(AlternativeTransport(action="organise"))
                self.declare(WeatherEvent(action="trigger"))
            else:
                self.missing_data.append("What is the current line delay?")
                self.halt()
        else:
            self.missing_data.append("What is the current line delay?")
            self.halt()
    
    # Rule for alternative transport
    @Rule(AlternativeTransport(action="organise"), salience=5)
    def organise_alternative_transport(self):
        
        self.session_state["fired_rules"].append("organise_alternative_transport")
        
        # calls running_as_booked and extracts alternative_transport    
        request_type = "running_as_booked"
        response, status = self.make_request(request_type)
        
        if status == 404:
            self.session_state["final_response"].append("\nALTERNATIVE TRANSPORT:\nPlease arrange for alternative transport for trains on the delayed line.\n")
        elif status == 200:
            if "alternative_transport" in response.keys():
                message = response['alternative_transport']
                self.session_state["final_response"].append(f"\nALTERNATIVE TRANSPORT: {message}")
            else:
                print("can't find this in the info...")
        else:
            print(F"Error: failed to retrieve alternative transport info...")
    
    # Rule for CLS2 declaration
    @Rule(DeclareCLS2(action="yes"), salience=4)
    def declare_CLS2(self):
        self.session_state["fired_rules"].append("declare_CLS2")      
        self.session_state["final_response"].append("\nCLS2 DECLARATION:\nPlease make a customer service level 2 (CLS2) declaration.\n")
    
    # Rule to inform caterers
    @Rule(InformCaterers(action="yes"), salience=3)
    def inform_caterers(self):
        self.session_state["fired_rules"].append("inform_caterers")
        self.session_state["final_response"].append("\nINFORM CATERERS:\nClass 321 services may be affected. Please inform caterers.\n")
    
    # Rule to find connectional matrix info
    @Rule(HoldConnections(action="yes"), salience=2)
    def hold_connections(self):
        
        self.session_state["fired_rules"].append("connectional_matrix")
    
        request_type = "matrix"
        response, status = self.make_request(request_type)
        
        if status == 404:
            self.session_state["final_response"].append("\nNO CONNECTIONS INFO WAS FOUND.")
        elif status == 200:
            self.session_state["final_response"].append("\nCONNECTIONAL INFO:")
            connections = []
            
            for i in response["connectional_matrix"]:
                info = i["rows"]
                rows = []
                for e in info:
                    # regex logic to split table row info
                    elements = re.match(r'^(.*?)\s+(\d+|N/A)\s+(\d+|N/A)\s*(.*)', e.strip())
                    if elements:
                        timings, mon_fri, sat_sun, notes = elements.groups()
                        
                        rows.append({
                            'time': timings.strip(),
                            'mon_fri': mon_fri,
                            'sat_sun': sat_sun,
                            'notes': notes
                        })
                    else:
                        rows.append({
                            'time': e,
                            'mon_fri': '',
                            'sat_sun': '',
                            'notes': None
                        })    
                
                c = "\nCONNECTION: " + i["item"] + ".\n"
                connections.append(c)
                for row in rows:
                    r = "Time: " + row["time"] + ". Hold Mon-Fri for " + row["mon_fri"] + " mins." + " Hold Sat-Sun for " + row["sat_sun"] + " mins. Notes: " + row["notes"] +".\n"
                    connections.append(r)
            self.session_state["final_response"].append(''.join(connections))
            self.session_state["final_response"].append("\nIF CONNECTIONS ARE HELD LONGER THAN THE ALLOTED TIME, PLEASE INFORM CONTROL.\n")

        else:
            print(F"Error: failed to retrieve connections info...")
    
    # ==== This section handles weather event contingencies ==== #
    
    @Rule(WeatherEvent(action="trigger"), salience=1)
    def weather_contingency(self):
        
        self.session_state["fired_rules"].append("weather_contingency")
        weather = get_weather()

        # frost/ice
        if weather["daily"]["temp_min"][0] <= 0.0:
            self.session_state["final_response"].append("\nWEATHER:")
            self.session_state["final_response"].append("\nThe minimum temperature is {weather['daily']['temp_min'][0]}. Drivers must set cab to Ice Mode to increase tollerance of LIM and prevent VCB tripping.")
        # snow
        if weather["current"]["snow"] > 0.0:
            self.session_state["final_response"].append("\nIt is currently snowing. Set speed restrictions to 60mph")
            if "declare_CLS2" not in self.session_state["fired_rules"]:
                self.declare(DeclareCLS2(action="yes"))
            if weather["daily"]["snow"][0] > 0.0 and weather["daily"]["snow"][1] > 0.0:
                self.session_state["final_response"].append("\nWEATHER:")
                self.session_state["final_response"].append("\nINACT EMERGENCY PLAN AND GOLD COMMAND DUE TO ADVERSE WINTER WEATHER.")
        # wind
        if weather["daily"]["wind_gusts_max"][0] >= 60.00 and weather["daily"]["wind_gusts_max"][0] < 70.00:
            self.session_state["final_response"].append("\nWEATHER:")
            self.session_state["final_response"].append("\nWIND 2: Be aware of the possibility of 'Wind 3' being reached.\nIf persistant for 4 hours update to Wind 3 and limit speed to 50mph.")
        elif weather["daily"]["wind_gusts_max"][0] >= 70.00 and weather["daily"]["wind_gusts_max"][0] < 90.00:
            self.session_state["final_response"].append("\nWEATHER:")
            self.session_state["final_response"].append("\nWIND 3: 50mph speed restriction in place for affected areas.")
        elif weather["daily"]["wind_gusts_max"][0] >= 90.00:
            self.session_state["final_response"].append("\nWEATHER:")
            self.session_state["final_response"].append("\nSUSPEND ALL SERVICES IN THE AFFECTED WEATHER FORECAST AREA!")
        # temperature
        if (weather["daily"]["temp_max"][0] >= 30.00 or weather["current"]["temp"] >= 30.00) and (weather["daily"]["temp_max"][0] < 32.00 or weather["current"]["temp"] < 32.00):
            if time(10,0) <= (self.session_state["time"]).time() <= time(23,0):
                self.session_state["final_response"].append("\nWEATHER:")
                self.session_state["final_response"].append("\nSet speed restriction to 80mph for overhead line equipment type 1.")
                self.session_state["final_response"].append("\nIF railclass 170, 321, 360 or 379 in operation and airconditioning IS NOT working, enact EMERGENCY RESCUE PLAN.")
            if time(12,0) <= (self.session_state["time"]).time() <= time(17,0):
                self.session_state["final_response"].append("\nWEATHER:")
                self.session_state["final_response"].append("\nSet speed restriction to 60mph for overhead line equipment type 2.")
                self.session_state["final_response"].append("\nIF railclass 170, 321, 360 or 379 in operation and airconditioning IS NOT working, enact EMERGENCY RESCUE PLAN.")
        elif (weather["daily"]["temp_max"][0] >= 32.00 or weather["current"]["temp"] >= 32.00) and (weather["daily"]["temp_max"][0] < 36.00 or weather["current"]["temp"] < 36.00):
            if time(6,0) <= (self.session_state["time"]).time() <= time(23,0):
                self.session_state["final_response"].append("\nWEATHER:")
                self.session_state["final_response"].append("\nSet speed restriction to 80mph for overhead line equipment type 1.")
                self.session_state["final_response"].append("\nIF railclass 170, 321, 360 or 379 in operation and airconditioning IS NOT working, enact EMERGENCY RESCUE PLAN.")
            if time(11,0) <= (self.session_state["time"]).time() <= time(20,0):
                self.session_state["final_response"].append("\nWEATHER:")
                self.session_state["final_response"].append("\nSet speed restriction to 60mph for overhead line equipment type 2.")
                self.session_state["final_response"].append("\nIF railclass 170, 321, 360 or 379 in operation and airconditioning IS NOT working, enact EMERGENCY RESCUE PLAN.")        
        elif (weather["daily"]["temp_max"][0] >= 36.00 or weather["current"]["temp"] >= 36.00) and (weather["daily"]["temp_max"][0] < 39.00 or weather["current"]["temp"] < 39.00):
            if time(6,0) <= (self.session_state["time"]).time() <= time(23,0):
                self.session_state["final_response"].append("\nWEATHER:")
                self.session_state["final_response"].append("\nSet speed restriction to 80mph for overhead line equipment type 1.")
                self.session_state["final_response"].append("\nIF railclass 170, 321, 360 or 379 in operation and airconditioning IS NOT working, enact EMERGENCY RESCUE PLAN.")           
            if time(11,0) <= (self.session_state["time"]).time() <= time(22,0):
                self.session_state["final_response"].append("\nWEATHER:")
                self.session_state["final_response"].append("\nSet speed restriction to 60mph for overhead line equipment type 2.")
                self.session_state["final_response"].append("\nIF railclass 170, 321, 360 or 379 in operation and airconditioning IS NOT working, enact EMERGENCY RESCUE PLAN.")

        self.declare(FinalResponse(action="trigger"))
    
    # Rule that builds and returns the final response to the chat    
    @Rule(FinalResponse(action="trigger"), salience=0)
    def push_response(self):
        final_response = "\n".join(self.session_state["final_response"])
        final_response += "\n\nIs there anything else I can help you with today?"
        self.missing_data.append(final_response)
        self.session_state = {}
        self.halt()