'''
Unit tests for chatbot scripts
'''

import unittest
from experta import *
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from chatbot_scripts.utils.load_station_code import return_station_code
from chatbot_scripts.utils.find_railcard import return_railcard_code
from chatbot_scripts.utils.ticket_websites import find_operator_site
from chatbot_scripts.utils.weather import get_weather
from chatbot_scripts.REngine import *
from chatbot_scripts.operational_events import *

class TestCases(unittest.TestCase):
    
    # === Testing UTILS ==== # 
    
    # testing load_station_code.py function
    def test_return_station_code(self):
        
        test_1 = {
            "info" : {
        "origin" : "leeds",
        "destination" : "sheffield"}}
    
        expected_output_1 = {
            "info" : {
        "origin" : "leeds",
        "destination" : "sheffield",
        "origin_code" : "LDS",
        "destination_code" : "SHF"}}
        
        test_2 = {
            "info" : {
        "origin" : "norwich",
        "destination" : "london liverpool street"}}
    
        expected_output_2 = {
            "info" : {
        "origin" : "norwich",
        "destination" : "london liverpool street",
        "origin_code" : "NRW",
        "destination_code" : "LST"}}
        
        self.assertEqual(return_station_code(test_1), expected_output_1)
        self.assertEqual(return_station_code(test_2), expected_output_2)
    
    # testing find_railcard.py function
    def test_return_railcard_code(self):
        
        test_1 = "young persons"
        test_2 = "senior"
        test_3 = "disabled railcard"
        expected_output_1 = ('young persons railcard', 'YNG')
        expected_output_2 = ('senior railcard', 'SRN')
        expected_output_3 = ('disabled persons railcard', 'DIS')

        self.assertEqual(return_railcard_code(test_1), expected_output_1)
        self.assertEqual(return_railcard_code(test_2), expected_output_2)
        self.assertEqual(return_railcard_code(test_3), expected_output_3)

    # testing ticket_website.py function
    def test_find_operator_site(self):
        
        test_1 = {'outward': 
    {'origin': 'SHF', 
     'destination': 'LDS', 
     'departure_time': '2025-05-17T12:02:00.000+01:00', 
     'arrival_time': '2025-05-17T13:25:00.000+01:00', 
     'cheapest': {
         'price': '£5.40', 
         'type': 'Advance (Standard Class)'
         }, 
     'changes': 0, 
     'operator': 'Northern'}, 
    'inward': {
        'origin': 'LDS', 
        'destination': 'SHF', 
        'departure_time': '2025-05-17T20:04:00.000+01:00', 
        'arrival_time': '2025-05-17T21:00:00.000+01:00', 
        'cheapest': 
            {
            'price': '£16.20', 
            'type': 'Advance (Standard Class)'
            }, 
            'changes': 0, 
            'operator': 'Northern'}}

        test_2 = {'outward': 
            {'origin': 'CBG',
             'destination': 'IPS',
             'departure_time': '2025-05-23T16:05:00.000+01:00',
             'arrival_time': '2025-05-23T17:27:00.000+01:00',
             'cheapest':
                 {'price': '£36.10',
                  'type': 'Anytime Day Single'},
                 'changes': 1,
                 'operator': 'Great Northern'}}
        
        expected_output_1 = "https://www.northernrailway.co.uk/tickets"
        expected_output_2 = "https://ticket.greatnorthernrail.com/search"
        
        self.assertEqual(find_operator_site(test_1['outward']['operator']), expected_output_1)
        self.assertEqual(find_operator_site(test_2['outward']['operator']), expected_output_2)
    
    # ==== Main scripts and engine tests ==== #
    
    # testing REngine.py 'booking' intention
    def test_intention_booking(self):
        
        engine = ChatBot("",
                         "",
                         {"action" : None,
                            "info" : {}},
                         None)
        engine.reset()
        engine.declare(Intention(action="booking"))
        engine.run()
        resp = "Could you please enter the train departure day, month and time?"
        assert resp in engine.response[0]
        
    # testing REngine.py 'train_delay' intention
    def test_intention_train_delay(self):
        
        engine = ChatBot({"outcomes" : [{
                        "entities" : ""}]},
                         "",
                         {"action" : None,
                            "info" : {}},
                         None)
        engine.reset()
        engine.declare(Intention(action="train_delay"))
        engine.run()
        resp = "Could you please enter the planned train departure time?"
        assert resp in engine.response[0]
    
    # testing REngine.py 'operational_event' intention
    def test_intention_operational_event(self):
        
        engine = ChatBot({"outcomes" : [{
                         "entities" : ""}]},
                         True,
                         {"action" : None,
                            "info" : {}},
                         None)
        engine.reset()
        engine.declare(Intention(action="operational_event"))
        engine.run()
        resp = "Please can you tell me which stations the event is between?"
        assert resp in engine.response
    
    # testing REngine.py 'train_delay' intention with semi_formed
    # session state
    def test_semiformed_train_delay(self):
        engine = ChatBot({"outcomes" : [{
                         "entities" : ""}]},
                         False,
                         {"action" : "train_delay",
                            "info" : {
                                "month_out" : "June",
                                "day_out" : 12,
                                "time_out" : "18:00:00",
                                "origin" : "Leeds",
                                "destination" : "York",
                                "current_station" : "Huddersfield",
                                "current_delay" : None
                                }},
                         None)
        engine.reset()
        engine.declare(Intention(action="train_delay"))
        engine.run()
        resp = "If available, please enter your current delay in minutes:"
        not_resp = "Where are you travelling to?"
        assert resp in engine.response[0]
        assert not_resp not in engine.response[0]
        
if __name__ == "__main__":
    unittest.main(verbosity=3)