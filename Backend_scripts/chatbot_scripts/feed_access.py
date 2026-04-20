'''
This file accesses the National Rail Online Jounrey Planner Data Feed
'''

from requests.auth import HTTPBasicAuth
from datetime import datetime
from dotenv import load_dotenv
import os
import requests
import xml.etree.ElementTree as ET

# for reformatting the month, day and time
def reformat_dt(month, day, time):
    months = {'january': 1, 'february': 2, 'march': 3, 'april': 4,
    'may': 5, 'june': 6, 'july': 7, 'august': 8,
    'september': 9, 'october': 10, 'november': 11, 'december': 12}
    month = month.lower()
    m = months.get(month)
    
    hour, min, sec = map(int, time.split(":"))
    
    dt = datetime(2025, m, day, hour, min, sec)
    reformatted = dt.strftime('%Y-%m-%dT%H:%M:%S')
    
    return reformatted

# this function accesses the National Rail online journey planner
# live data feed, inputs the user booking query and returns booking info.
def form_request(query):
    load_dotenv(dotenv_path='Backend_scripts\chatbot_scripts\.env')
    USER=os.getenv("USER")
    PASS=os.getenv("PASS")

    wsdl = "https://ojp.nationalrail.co.uk/webservices/jpservices.wsdl"
    session = requests.Session()
    session.auth = HTTPBasicAuth(USER, PASS)
    session.verify = True
    
    # finding and reformatting query info
    origin_code = query["info"]["origin_code"]
    destination_code = query["info"]["destination_code"]
    out_time = reformat_dt(query["info"]["month_out"], 
                           query["info"]["day_out"], 
                           query["info"]["time_out"])
    if query["info"]["day_ret"] != None:
        ret_time = reformat_dt(query["info"]["month_ret"], 
                            query["info"]["day_ret"], 
                            query["info"]["time_ret"])
    try:
        adults = int(query["info"]["adults"].split()[0])
    except:
        adults = 1
        
    if query["info"]["children"] != None:
        try:
            children = int(query["info"]["children"].split()[0])
        except:
            children = 0
    else:
        children = 0

    if query["info"]["railcard"] != None:
        card_code = query["info"]["card_code"]
    
    # generating XML response for single journey
    if query["info"]["day_ret"] == None:
        if query["info"]["railcard"] == None:
            xml_body = f'''<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
                xmlns:jpd="http://www.thalesgroup.com/ojp/jpdlr" xmlns:com="http://www.thalesgroup.com/ojp/common">
                <soapenv:Header/>
                <soapenv:Body>
                <jpd:RealtimeJourneyPlanRequest>
                <jpd:origin>
                <com:stationCRS>{origin_code}</com:stationCRS>
                </jpd:origin>
                <jpd:destination>
                <com:stationCRS>{destination_code}</com:stationCRS>
                </jpd:destination>
                <jpd:realtimeEnquiry>STANDARD</jpd:realtimeEnquiry>
                <jpd:outwardTime>
                <jpd:departBy>{out_time}</jpd:departBy>
                </jpd:outwardTime>
                <jpd:directTrains>false</jpd:directTrains>
                <jpd:fareRequestDetails>
                <jpd:passengers>
                <com:adult>{adults}</com:adult>
                <com:child>{children}</com:child>
                </jpd:passengers>
                <jpd:fareClass>ANY</jpd:fareClass>
                </jpd:fareRequestDetails>
                </jpd:RealtimeJourneyPlanRequest>
                </soapenv:Body>
                </soapenv:Envelope>
                '''
        # single journey with a railcard
        elif query["info"]["railcard"] != None:
            xml_body = f'''<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
                xmlns:jpd="http://www.thalesgroup.com/ojp/jpdlr" xmlns:com="http://www.thalesgroup.com/ojp/common">
                <soapenv:Header/>
                <soapenv:Body>
                <jpd:RealtimeJourneyPlanRequest>
                <jpd:origin>
                <com:stationCRS>{origin_code}</com:stationCRS>
                </jpd:origin>
                <jpd:destination>
                <com:stationCRS>{destination_code}</com:stationCRS>
                </jpd:destination>
                <jpd:realtimeEnquiry>STANDARD</jpd:realtimeEnquiry>
                <jpd:outwardTime>
                <jpd:departBy>{out_time}</jpd:departBy>
                </jpd:outwardTime>
                <jpd:directTrains>false</jpd:directTrains>
                <jpd:fareRequestDetails>
                <jpd:passengers>
                <com:adult>{adults}</com:adult>
                <com:child>{children}</com:child>
                </jpd:passengers>
                <jpd:fareClass>ANY</jpd:fareClass>
                <jpd:railcard>
                <jpd:code>{card_code}</jpd:code>
                <jpd:count>1</jpd:count>
                </jpd:railcard>
                </jpd:fareRequestDetails>
                </jpd:RealtimeJourneyPlanRequest>
                </soapenv:Body>
                </soapenv:Envelope>
                '''
    # specific return journey without a railcard
    elif query["info"]["day_ret"] != None:
        if query["info"]["railcard"] == None:
            xml_body = f'''<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
                xmlns:jpd="http://www.thalesgroup.com/ojp/jpdlr" xmlns:com="http://www.thalesgroup.com/ojp/common">
                <soapenv:Header/>
                <soapenv:Body>
                <jpd:RealtimeJourneyPlanRequest>
                <jpd:origin>
                <com:stationCRS>{origin_code}</com:stationCRS>
                </jpd:origin>
                <jpd:destination>
                <com:stationCRS>{destination_code}</com:stationCRS>
                </jpd:destination>
                <jpd:realtimeEnquiry>STANDARD</jpd:realtimeEnquiry>
                <jpd:outwardTime>
                <jpd:departBy>{out_time}</jpd:departBy>
                </jpd:outwardTime>
                <jpd:inwardTime>
                <jpd:departBy>{ret_time}</jpd:departBy>
                </jpd:inwardTime>
                <jpd:directTrains>false</jpd:directTrains>
                <jpd:fareRequestDetails>
                <jpd:passengers>
                <com:adult>{adults}</com:adult>
                <com:child>{children}</com:child>
                </jpd:passengers>
                <jpd:fareClass>ANY</jpd:fareClass>
                </jpd:fareRequestDetails>
                </jpd:RealtimeJourneyPlanRequest>
                </soapenv:Body>
                </soapenv:Envelope>
                '''
        # specific return journey with a railcard
        elif query["info"]["railcard"] != None:
            xml_body = f'''<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
                xmlns:jpd="http://www.thalesgroup.com/ojp/jpdlr" xmlns:com="http://www.thalesgroup.com/ojp/common">
                <soapenv:Header/>
                <soapenv:Body>
                <jpd:RealtimeJourneyPlanRequest>
                <jpd:origin>
                <com:stationCRS>{origin_code}</com:stationCRS>
                </jpd:origin>
                <jpd:destination>
                <com:stationCRS>{destination_code}</com:stationCRS>
                </jpd:destination>
                <jpd:realtimeEnquiry>STANDARD</jpd:realtimeEnquiry>
                <jpd:outwardTime>
                <jpd:departBy>{out_time}</jpd:departBy>
                </jpd:outwardTime>
                <jpd:inwardTime>
                <jpd:departBy>{ret_time}</jpd:departBy>
                </jpd:inwardTime>
                <jpd:directTrains>false</jpd:directTrains>
                <jpd:fareRequestDetails>
                <jpd:passengers>
                <com:adult>{adults}</com:adult>
                <com:child>{children}</com:child>
                </jpd:passengers>
                <jpd:fareClass>ANY</jpd:fareClass>
                <jpd:railcard>
                <jpd:code>{card_code}</jpd:code>
                <jpd:count>1</jpd:count>
                </jpd:railcard>
                </jpd:fareRequestDetails>
                </jpd:RealtimeJourneyPlanRequest>
                </soapenv:Body>
                </soapenv:Envelope>
                '''
    headers = {
        "Content-Type": "text/xml",
    }
        
    response = session.post(
        url=wsdl,
        data=xml_body,
        headers=headers
    )
    return response

# This function extracts useful ticket info from the complex XML response
def extract_journey(query):
            
    # call the post request function
    res = form_request(query)
    # markers for extracting info
    xml_descr = {
        'soap': 'http://schemas.xmlsoap.org/soap/envelope/',
        'jpdlr': 'http://www.thalesgroup.com/ojp/jpdlr',
        'com': 'http://www.thalesgroup.com/ojp/common',
    }
    
    # make the tree
    root = ET.fromstring(res.content)
    
    # get info from a specific journey
    def get_info(journey, query):
    
        origin_out = journey.find('jpdlr:origin', xml_descr).text
        destination_out = journey.find('jpdlr:destination', xml_descr).text
        depart_out = journey.find('.//jpdlr:timetable/jpdlr:scheduled/jpdlr:departure', xml_descr).text
        arrive_out = journey.find('.//jpdlr:timetable/jpdlr:scheduled/jpdlr:arrival', xml_descr).text
        
        prices = journey.findall('jpdlr:fare', xml_descr)
        min_p = float('inf')
        cheap_desc = None

        # if its an open return find anytime or open return here
        if query["info"]["ticket"] == "open return":
             #code SOR
            for price in prices:
                t = int(price.find('com:totalPrice', xml_descr).text)
                d = price.find('com:description', xml_descr).text
                type = price.find('.//com:typeCode', xml_descr)
                if type.text == "SOR":
                    min_p = t
                    cheap_desc = d
                    minimum_price = f"£{format(min_p/100, '.2f')}"
                    break
                else:
                    if t < min_p:
                        min_p = t
                        cheap_desc = d + "\nNo open returns were found!"          
                    minimum_price = f"£{format(min_p/100, '.2f')}"
                    
        # if its off peak return
        elif query["info"]["ticket"] == "off peak return":
             #code SVR
            for price in prices:
                t = int(price.find('com:totalPrice', xml_descr).text)
                d = price.find('com:description', xml_descr).text
                type = price.find('.//com:typeCode', xml_descr)
                if type.text == "SVR":
                    min_p = t
                    cheap_desc = d
                    minimum_price = f"£{format(min_p/100, '.2f')}"
                    break
                else:
                    if t < min_p:
                        min_p = t
                        cheap_desc = d + "\nNo off-peak returns were found!"               
                    minimum_price = f"£{format(min_p/100, '.2f')}"

        # normal single or return types
        elif query["info"]["ticket"] == "single" or query["info"]["ticket"] == "return":
            for price in prices:
                total = int(price.find('com:totalPrice', xml_descr).text)
                desc = price.find('com:description', xml_descr).text
                if total < min_p:
                    min_p = total
                    cheap_desc = desc
            
            minimum_price = f"£{format(min_p/100, '.2f')}"
        
        legs = journey.findall('.//jpdlr:leg', xml_descr)
        changes = max(0, len(legs) - 1)
        
        operator = journey.find('.//jpdlr:operator/com:name', xml_descr).text
        
        return {
            'origin' : origin_out,
            'destination' : destination_out,
            'departure_time' : depart_out,
            'arrival_time' : arrive_out,
            'cheapest' : {'price':minimum_price, 
                        'type':cheap_desc},
            'changes' : changes,
            'operator' : operator}
    
    ticket_info = {}
    
    # handle both outward and inward journey
    outward = root.find('.//jpdlr:outwardJourney', xml_descr)

    if outward == None:
        return("Outward journey not available! Please try a searching for a different journey.")
    
    if outward != None:
        ticket_info["outward"] = get_info(outward, query)
    try:
        inward = root.find('.//jpdlr:inwardJourney', xml_descr)
        if inward != None:
            ticket_info["inward"] = get_info(inward, query)
    except:
        None
    return ticket_info

# === Tests used during development === #

# # single without railcard
# test_1 = {'action': 'booking', 
#         'info': {
#          'month_out': 'May',
#          'day_out': 10,
#          'time_out': '17:00:00',
#          'month_ret': None,
#          'day_ret': None,
#          'time_ret': None,
#          'origin': 'Norwich',
#          'destination': 'Ipswich',
#          'ticket': 'single',
#          'adults': '1 adult',
#          'children': '0 children',
#          'railcard': None,
#          'card_code': None,
#          'origin_code': 'NRW',
#          'destination_code': 'IPS'}}

# # single with railcard
# test_2 = {'action': 'booking', 
#         'info': {
#          'month_out': 'May',
#          'day_out': 10,
#          'time_out': '17:00:00',
#          'month_ret': None,
#          'day_ret': None,
#          'time_ret': None,
#          'origin': 'Norwich',
#          'destination': 'Ipswich',
#          'ticket': 'single',
#          'adults': '1 adult',
#          'children': '0 children',
#          'railcard': '16-25 Railcard',
#          'card_code': 'YNG',
#          'origin_code': 'NRW',
#          'destination_code': 'IPS'}}

# # return without railcard
# test_3 = {'action': 'booking', 
#         'info': {
#          'month_out': 'May',
#          'day_out': 10,
#          'time_out': '17:00:00',
#          'month_ret': 'June',
#          'day_ret': 4,
#          'time_ret': '11:30:00',
#          'origin': 'Norwich',
#          'destination': 'Ipswich',
#          'ticket': 'single',
#          'adults': '1 adult',
#          'children': '0 children',
#          'railcard': None,
#          'card_code': None,
#          'origin_code': 'NRW',
#          'destination_code': 'IPS'}}

# # return with railcard
# test_4 = {'action': 'booking', 
#         'info': {
#          'month_out': 'May',
#          'day_out': 20,
#          'time_out': '17:00:00',
#          'month_ret': None,
#          'day_ret': None,
#          'time_ret': None,
#          'origin': 'Norwich',
#          'destination': 'Ipswich',
#          'ticket': 'open return',
#          'adults': '1 adult',
#          'children': '0 children',
#          'railcard': '16-25 Railcard',
#          'card_code': 'YNG',
#          'origin_code': 'NRW',
#          'destination_code': 'IPS'}}

# open return with railcard
# test_5 = {'action': 'booking', 
#         'info': {
#          'month_out': 'June',
#          'day_out': 1,
#          'time_out': '20:00:00',
#          'month_ret': None,
#          'day_ret': None,
#          'time_ret': None,
#          'origin': 'Norwich',
#          'destination': 'Ipswich',
#          'ticket': 'open return',
#          'adults': '1 adult',
#          'children': '0 children',
#          'railcard': '16-25 Railcard',
#          'card_code': 'YNG',
#          'origin_code': 'NRW',
#          'destination_code': 'IPS'}}

# test_6 = {'action': 'booking',
#           'info': {'month_out': 'June',
#                    'day_out': 7,
#                    'time_out': '20:00:00',
#                    'month_ret': None,
#                    'day_ret': None,
#                    'time_ret': None,
#                    'origin': 'London liverpool street',
#                    'destination': 'Norwich',
#                    'ticket': 'off peak return',
#                    'adults': '1 adult',
#                    'children': '1 child',
#                    'railcard': 'young persons railcard',
#                    'card_code': 'YNG',
#                    'origin_code': 'LST',
#                    'destination_code': 'NRW'}}

# test_7 = {'action': 'booking',
#           'info': 
#               {'month_out': 'August',
#                'day_out': 25,
#                'time_out': '18:00:00',
#                'month_ret': None,
#                'day_ret': None,
#                'time_ret': None,
#                'origin': 'york',
#                'destination': 'leeds',
#                'ticket': 'open return',
#                'adults': '1 adult',
#                'children': None,
#                'railcard': None,
#                'card_code': None,
#                'origin_code': 'YRK',
#                'destination_code': 'LDS'}
#             }
# test_8 = {'action': 'booking', 'info': {'month_out': 'May', 'day_out': 20, 'time_out': '17:00:00', 'month_ret': None, 'day_ret': None, 'time_ret': None, 'origin': 'norwich', 'destination': 'birmingham', 'ticket': 'single', 'adults': 'me', 'children': None, 'railcard': None, 'card_code': None, 'origin_code': 'NRW', 'destination_code': 'BHI'}}
# test_9 = {'action': 'booking', 'info': {'month_out': 'May', 'day_out': 24, 'time_out': '15:00:00', 'month_ret': None, 'day_ret': None, 'time_ret': None, 'origin': 'sheffield', 'destination': 'york', 'ticket': 'open return', 'adults': '1 adult', 'children': None, 'railcard': None, 'card_code': None, 'origin_code': 'SHF', 'destination_code': 'YRK'}}

# resp = extract_journey(test_7)
# print(resp)