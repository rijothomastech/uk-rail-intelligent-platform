''''
THIS WAS NOT USED IN THE FINAL PROJECT AS WE SWITCHED TO USING THE NATIONAL RAIL
ONLINE JOURNEY PLANNER LIVE DATA FEED. HOWEVER, WE LEFT THIS SCRIPT IN THE PACKAGE
TO DEMONSTRATE THAT WE COULD HAVE ACHEIVED TICKET BOOKING USING WEB SCRAPING.

Web scraper to find the top 3 cheapest train tickets for any journey query and return them.
'''

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.keys import Keys
import time

def find_ticket(user_input):
    
    origin = user_input["info"]["origin"]
    destination = user_input["info"]["destination"]
    if "origin_code" in user_input["info"].keys():
        origin_code = user_input["info"]["origin_code"]
    if "destination_code" in user_input["info"].keys():
        destination_code = user_input["info"]["destination_code"]
    ticket = user_input["info"]["ticket"]
    month_out = user_input["info"]["month_out"]
    day_out = user_input["info"]["day_out"]
    time_out = user_input["info"]["time_out"]
    if time_out != None:
        hrs_out = time_out[0:2]
        mins_out = time_out[3:5]
    if ticket == "return":
        month_ret = user_input["info"]["month_ret"]
        day_ret = user_input["info"]["day_ret"]
        time_ret = user_input["info"]["time_ret"]
        if time_ret != None:
            hrs_ret = time_ret[0:2]
            mins_ret = time_ret[3:5]
    adults = int(user_input["info"]["adults"].split()[0])
    if user_input["info"]["children"] != None:
        children = int(user_input["info"]["children"].split()[0])
    else:
        children = 0
    if user_input["info"]["railcard"] != None:
        railcard = str(user_input["info"]["railcard"])
    
    
    website = "https://www.traintickets.com/?/"
    web_driver = "Backend_scripts\chatbot_scripts\Assetts\chromedriver-win64\chromedriver-win64\chromedriver.exe"

    options = webdriver.ChromeOptions()
    options.add_experimental_option(name="detach", value=True)
    # options.add_argument("--headless")
    service = Service(executable_path=web_driver)
    driver = webdriver.Chrome(options=options, service=service)

    driver.get(website)
    Xpaths = {
        "originClick" : "//*[@id='search-form']/div/div[1]/div[1]/div",
        "origin" : "//input[contains(@id, 'origin')]",
        "destClick" : "//*[@id='search-form']/div/div[1]/div[2]/div",
        "destination" : "//input[contains(@id, 'destination')]",
        "showMonthOut" : "//*[@id='depart']/div/div[2]/div[1]/div[1]",
        "selectMonthOut" : "//*[@id='depart']/div/div[2]/div[1]/button[2]",
        "selectDateOut" : "//*[@id='departdate']",
        "selectReturn" : "//*[@id='returndate']",
        "showMonthRet" : "//*[@id='return']/div/div[2]/div[1]/div[1]",
        "selectMonthRet" : "//*[@id='return']/div/div[2]/div[1]/button[2]",
        "clickHrsOut" : "//*[@id='depart']/div/div[3]/select[2]",
        "clickMinsOut" : "//*[@id='depart']/div/div[3]/select[3]",
        "confirmDateTimeOut" : "//*[@id='depart']/div/div[4]/button[3]",
        "clickHrsRet" : "//*[@id='return']/div/div[3]/select[2]",
        "clickMinsRet" : "//*[@id='return']/div/div[3]/select[3]",
        "confirmDateTimeRet" : "//*[@id='return']/div/div[4]/button[3]",
        "searchButton" : "//button[contains(@id, 'searchButton')]",
    }
    # origin
    driver.find_element(by='xpath', value=Xpaths["originClick"]).click()
    originSelect = driver.find_element(by='xpath', value=Xpaths["origin"])
    originSelect.send_keys(origin)
    wait = WebDriverWait(driver, 2)
    # first try matching the capitalised station name to the active and non-active elements
    try:
        try:
            o = wait.until(EC.element_to_be_clickable((By.XPATH, f"//div[@class='dropdown-item  active']/span[1][contains(text(), '{origin_code}')]")))
            o.click()
        except:
            o = wait.until(EC.element_to_be_clickable((By.XPATH, f"//div[@class='dropdown-item  ']/span[1][contains(text(), '{origin_code}')]")))
            o.click()
    # then try matching the station code to the active and non-active elements
    except:
        try:
            o = wait.until(EC.element_to_be_clickable((By.XPATH, f"//div[@class='dropdown-item  active']/span[2][contains(text(), '{origin.title()}')]")))
            o.click()
        except:
            o = wait.until(EC.element_to_be_clickable((By.XPATH, f"//div[@class='dropdown-item  ']/span[2][contains(text(), '{origin.title()}')]")))
            o.click()
        
    #destination
    destSelect = driver.find_element(by='xpath', value=Xpaths["destination"])
    destSelect.send_keys(destination)
    wait = WebDriverWait(driver, 2)
    # first try matching the capitalised station name to the active and non-active elements
    try:
        try:
            d = wait.until(EC.element_to_be_clickable((By.XPATH, f"//div[@class='dropdown-item  active']/span[1][contains(text(), '{destination_code}')]")))
            d.click()
        except:
            d = wait.until(EC.element_to_be_clickable((By.XPATH, f"//div[@class='dropdown-item ']/span[1][contains(text(), '{destination_code}')]")))
            d.click()
    # then try matching the station code to the active and non-active elements
    except:
        try:
            d = wait.until(EC.element_to_be_clickable((By.XPATH, f"//div[@class='dropdown-item  active']/span[2][contains(text(), '{destination.title()}')]")))
            d.click()
        except:
            d = wait.until(EC.element_to_be_clickable((By.XPATH, f"//div[@class='dropdown-item  ']/span[2][contains(text(), '{destination.title()}')]")))
            d.click()
    
    # click calendar
    driver.find_element(by='xpath', value=Xpaths["selectDateOut"]).click()
    
    #select month
    def month_helper(showmonth, monthselector, month):
        cur_month = driver.find_element(by='xpath', value=Xpaths[showmonth])
        if cur_month.text != month:
            driver.find_element(by='xpath', value=Xpaths[monthselector]).click()
            month_helper(showmonth, monthselector, month)
        else:
            return
    month_helper("showMonthOut", "selectMonthOut", month_out)
    
    #select date
    try:
        driver.find_element(by='xpath', value=f"//button[contains(text(), {day_out})]").click()
    except:
        print(Exception)
    
    # select Hrs
    driver.find_element(by='xpath', value=Xpaths["clickHrsOut"]).click()
    driver.find_element(by='xpath', value=f"//*[@id='depart']/div/div[3]/select[2]/option[contains(text(), {hrs_out})]").click()
    
    #select Mins
    driver.find_element(by='xpath', value=Xpaths["clickMinsOut"]).click()
    driver.find_element(by='xpath', value=f"//*[@id='depart']/div/div[3]/select[3]/option[contains(text(), {mins_out})]").click()
    
    # confirm datetime selection
    driver.find_element(by='xpath', value=Xpaths["confirmDateTimeOut"]).click()

    if ticket == "return":
        # click return calendar
        driver.find_element(by='xpath', value=Xpaths["selectReturn"]).click()
        #select month
        month_helper("showMonthRet", "selectMonthRet", month_ret)
        #select date
        try:
            driver.find_element(by='xpath', value=f"//*[@id='return']//button[contains(text(), {day_ret})]").click()
        except:
            print(Exception)
            
        # select Hrs
        driver.find_element(by='xpath', value=Xpaths["clickHrsRet"]).click()
        driver.find_element(by='xpath', value=f"//*[@id='return']/div/div[3]/select[2]/option[contains(text(), {hrs_ret})]").click()
        
        #select Mins
        driver.find_element(by='xpath', value=Xpaths["clickMinsRet"]).click()
        driver.find_element(by='xpath', value=f"//*[@id='return']/div/div[3]/select[3]/option[contains(text(), {mins_ret})]").click()
        
        # confirm datetime selection
        driver.find_element(by='xpath', value=Xpaths["confirmDateTimeRet"]).click()

    # Add adults
    if adults > 1:
        driver.find_element(by='xpath', value="//*[@id='adults']").click()
        driver.find_element(by='xpath', value=f"//*[@id='adults']/option[contains(@value, {adults})]").click()
    
    # Add children
    if children > 0:
        driver.find_element(by='xpath', value="//*[@id='children']").click()
        driver.find_element(by='xpath', value=f"//*[@id='children']/option[contains(@value, {children})]").click()
    
    # Add railcard if one exists
    if user_input["railcard"] != None:
        driver.find_element(by='xpath', value="//*[@id='search-form']/div/div[3]/div[2]/div[1]/div/div/button").click()
        driver.find_element(by='xpath', value="//*[@id='card:0']").click()
        driver.find_element(by='xpath', value=f"//*[@id='card:0']/option[contains(text(), '{railcard}')]").click()
        driver.find_element(by='xpath', value="//*[@id='search-form']/div/div[3]/div[2]/div[1]/div/div/div/div[2]/button[2]").click()
        
    # search
    driver.find_element(by='xpath', value=Xpaths["searchButton"]).click()
    
    # return info table    
    time.sleep(15)
    
    wait = WebDriverWait(driver, 4)
    journeys = []
    for i in range(1,4,1):
        
        try:
            date = wait.until(EC.element_to_be_clickable((By.XPATH, f"//*[@id='outbound']/li[{i}]/div[1]/div[1]/div[1]/div[1]")))
            departure_time  = wait.until(EC.element_to_be_clickable((By.XPATH, f"//*[@id='outbound']/li[{i}]/div[1]/div[1]/div[2]/span[1]/span[1]")))
            duration = wait.until(EC.element_to_be_clickable((By.XPATH, f"//*[@id='outbound']/li[{i}]/div[1]/div[1]/div[2]/span[1]/span[2]/span[2]")))
            arrival_time = wait.until(EC.element_to_be_clickable((By.XPATH, f"//*[@id='outbound']/li[{i}]/div[1]/div[1]/div[2]/span[2]")))
            price = wait.until(EC.element_to_be_clickable((By.XPATH, f"//*[@id='outbound']/li[{i}]/div[1]/div[2]/div/span")))
            no_changes = wait.until(EC.element_to_be_clickable((By.XPATH, f"//*[@id='outbound']/li[{i}]/div[1]/div[1]/div[4]/div[2]/div/div")))
            depart_station = wait.until(EC.element_to_be_clickable((By.XPATH, f"//*[@id='outbound']/li[{i}]/div[1]/div[1]/div[3]/span[1]")))
            arrive_station = wait.until(EC.element_to_be_clickable((By.XPATH, f"//*[@id='outbound']/li[{i}]/div[1]/div[1]/div[3]/span[2]")))
            # buttonClick = wait.until(EC.element_to_be_clickable((By.XPATH, f"//*[@id='outbound']/li[{i}]//button[contains(text(), 'SELECT')]")))
            hyperlink = driver.current_url
            
            journey = {
                "date" : date.text,
                "departure_time" : departure_time.text,
                "duration" : duration.text,
                "arrival_time" : arrival_time.text,
                "price" : price.text,
                "no_changes" : no_changes.text,
                "depart_station" : depart_station.text,
                "arrive_station" : arrive_station.text,
                "link to tickets" : hyperlink
            }
            journeys.append(journey)
        except:
            journeys.append(None)
        
    driver.quit()
    
    return journeys

# user_input = {'action': 'booking', 
#               'month_out': 'April', 
#               'day_out': 25, 
#               'time_out': '10:00:00', 
#               'month_ret': 'April', 
#               'day_ret': 26, 
#               'time_ret': '17:00:00',
#               'origin' : 'leeds',
#               'destination' : 'Manchester',
#               'origin_code': 'LDS', 
#               'destination_code': 'MAN',
#               'ticket': 'return', 
#               'adults': "1 adult",
#               'children' : None,
#               'railcard' : None}
# tickets = find_ticket(user_input)
# print(tickets)