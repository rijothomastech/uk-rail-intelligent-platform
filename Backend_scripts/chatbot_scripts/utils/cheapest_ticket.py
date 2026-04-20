'''
THIS WAS NOT USED IN THE FINAL PROJECT AS WE SWITCHED TO USING THE NATIONAL RAIL
ONLINE JOURNEY PLANNER LIVE DATA FEED. HOWEVER, WE LEFT THIS SCRIPT IN THE PACKAGE
TO DEMONSTRATE THAT WE COULD HAVE ACHEIVED TICKET BOOKING USING WEB SCRAPING AND 
RETRIEVED THE CHEAPEST RETURNED TICKET.

Finds the cheapest returned ticket from the Web Scraper
'''
import re

def find_cheapest(journey_array):
    min_price = float('inf')
    for i in range(len(journey_array)):
        price = journey_array[i]["price"]
        match = re.search(r'£\d+(?:\.\d{2})?', price)
        if match:
            total = match.group()
            total_price = float(total.replace('£', ''))
            if total_price <= min_price:
                min_price = total_price
                cheapest = journey_array[i]
    return cheapest