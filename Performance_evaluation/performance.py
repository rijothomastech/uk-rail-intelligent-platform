import asyncio
import websockets
import requests
import time

WS_URL = "ws://127.0.0.1:8000/ws/{}"
CHAT_URL = "http://127.0.0.1:8000/chat"

tests = [
    ("Hi", "01"),
    ("Can I book a ticket please?", "02"),
    ("I need train delay info", "03"),
    ("i want a contingency plan", "04"),
    ("thanks", "05")
]
resp_times = {}
websocket_id = {}

# post request to /chat
def message(message, user_id):
    while not websocket_id.get(user_id, False):
        time.sleep(0.01)
    # User message request time
    print(f"{user_id}: Message: {message}")
    payload = {"message": message, "user_id": user_id}
    resp_times[user_id] = {}
    resp_times[user_id]['start'] = time.perf_counter()
    try:
        # make a http request to /chat endpoint
        res = requests.post(CHAT_URL, json=payload)
    except:
        print(f"Error with request...")

# websocket connector
async def websocket_connection(user_id):
    ws_url = WS_URL.format(user_id)
    try:
        async with websockets.connect(ws_url) as websocket:
            websocket_id[user_id] = True
            while True:
                response = await websocket.recv()
                print(f"{user_id}: websocket response: {response}")
                # Record response time
                resp_times[user_id]['end'] = time.perf_counter()
                break # ensures a new message with different intent can be sent.
    except:
        print(f"Websocket error...")

# performance test
async def p_test():
    # connect
    ws_tasks = [websocket_connection(uid) for _, uid in tests]
    ws_runner = asyncio.gather(*ws_tasks)

    # wait for websocket connections
    await asyncio.sleep(1)

    # user requests
    for msg, uid in tests:
        message(msg, uid)

    await ws_runner

    # results
    print("\nResults:")
    total = 0
    for k, v in resp_times.items():
        d = v["end"] - v["start"]
        total += d
        print(f"Message id {k} time: {d:.3f}s")

    avg_time = total / len(tests)
    print(f"\nAvg response time: {avg_time:.3f}s")

asyncio.run(p_test())