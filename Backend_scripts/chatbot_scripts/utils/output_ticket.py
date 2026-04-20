from datetime import datetime

def print_formatted(info):
    
    if "outward" not in info.keys():
        return f'''This is the cheapest ticket I could find: 
    Outbound: {info['date']} at {info['departure_time']}. 
    From: {info['depart_station']}. 
    To: {info['arrive_station']}. 
    Duration: {info['duration']} mins. 
    Arrival Time: {info['arrival_time']}. 
    Price: {info['price']}. 
    No of changes: {info['no_changes']}.'''
    else:
        if "inward" not in info.keys():
            depart = datetime.fromisoformat(info['outward']['departure_time'])
            departure_time = depart.strftime('%H:%M on the %d of %B')
            arrive = datetime.fromisoformat(info['outward']['arrival_time'])
            arrival_time = arrive.strftime('%H:%M on the %d of %B')
            duration = int((arrive-depart).total_seconds()/60)
            
            # returns outbound ticket info only
            return f'''This is the cheapest ticket I could find: 
    Outbound: at {departure_time}. 
    From: {info['outward']['origin']}. 
    To: {info['outward']['destination']}. 
    Duration: {duration} mins. 
    Arrival Time: {arrival_time}. 
    Price: {info['outward']['cheapest']['price']}. 
    Ticket type: {info['outward']['cheapest']['type']}. 
    No of changes: {info['outward']['changes']}'''
        else:
            depart_out = datetime.fromisoformat(info['outward']['departure_time'])
            departure_time_out = depart_out.strftime('%H:%M on the %d of %B')
            arrive_out = datetime.fromisoformat(info['outward']['arrival_time'])
            arrival_time_out = arrive_out.strftime('%H:%M on the %d of %B')
            duration_out = int((arrive_out-depart_out).total_seconds()/60)
            depart_ret = datetime.fromisoformat(info['inward']['departure_time'])
            departure_time_ret = depart_ret.strftime('%H:%M on the %d of %B')
            arrive_ret = datetime.fromisoformat(info['inward']['arrival_time'])
            arrival_time_ret = arrive_ret.strftime('%H:%M on the %d of %B')
            duration_ret = int((arrive_ret-depart_ret).total_seconds()/60)
            # returns outbound and inbound
            return f'''This is the cheapest ticket I could find: 
    Outbound: at {departure_time_out}. 
    From: {info['outward']['origin']}. 
    To: {info['outward']['destination']}. 
    Duration: {duration_out} mins. 
    Arrival Time: {arrival_time_out}. 
    Price: {info['outward']['cheapest']['price']}. 
    Ticket type: {info['outward']['cheapest']['type']}. 
    No of changes: {info['outward']['changes']}. 
    Return: at {departure_time_ret}. 
    From: {info['inward']['origin']}. 
    To: {info['inward']['destination']}. 
    Duration: {duration_ret} mins. 
    Arrival Time: {arrival_time_ret}. 
    Price: {info['inward']['cheapest']['price']}. 
    Ticket type: {info['inward']['cheapest']['type']}. 
    No of changes: {info['inward']['changes']}.'''

# test = 
# {'outward': 
# {'origin': 'NRW',
# 'destination': 'COL',
# 'departure_time': '2025-05-20T17:00:00.000+01:00',
# 'arrival_time': '2025-05-20T17:59:00.000+01:00',
# 'cheapest': 
# {'price': '£9.50',
# 'type': 'Advance (Standard Class)'},
# 'changes' : 0,
# 'operator': 'Greater Anglia'}}

# test_1 = print_formatted(test)
# print(test_1)