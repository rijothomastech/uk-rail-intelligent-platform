from datetime import datetime

# reformat datetime
def dateTime_reformat(Query, dateTime, journey_type, missing_data):
    
    try:
        #check date is valid
        #reformat to get date, month, time
        d = datetime.fromisoformat(dateTime)
        if Query.action == "booking":
            date_comparitor = d.replace(tzinfo=None)
            date_now = datetime.now()
            month_now = date_now.strftime("%m")
            if date_comparitor >= date_now:
                # checks the return journey is after the outgoing journey otherwise prompts re-entery
                if journey_type == "return":
                    out_date = f"{Query.info['month_out']}, {Query.info['day_out']}, {Query.info['time_out']}"
                    out_date = datetime.strptime(out_date, "%B, %d, %H:%M:%S")
                    out_date = out_date.replace(year=2025)
                    out_date = out_date.replace(tzinfo=None)
                    if date_comparitor > out_date:
                        month = d.strftime("%B")
                        comparitor_month = d.strftime("%m")
                        day = d.day
                        time = d.strftime("%H:%M:%S")
                        # is the datetime within a couple of months
                        if int(comparitor_month) < int(month_now)+5:
                            return month, day, time, missing_data
                        else:
                            missing_data.insert(0, "Sorry, you can't book a train this far ahead in the UK. Please enter a date and time within the next few months:")
                            return None, None, None, missing_data
                    else:
                        missing_data.insert(0, "Return journey must be after the outgoing journey. Please re-enter the return journey")
                        return None, None, None, missing_data
                elif journey_type == "out":
                    month = d.strftime("%B")
                    comparitor_month = d.strftime("%m")
                    day = d.day
                    time = d.strftime("%H:%M:%S")
                    # is the datetime within a couple of months
                    if int(comparitor_month) < int(month_now)+5:
                        return month, day, time, missing_data
                    else:
                        missing_data.insert(0, "Sorry, you can't book a train this far ahead in the UK. Please enter a date and time within the next few months:")
                        return None, None, None, missing_data
            else:
                missing_data.insert(0, "Sorry, the date and time you entered is in the past. Please enter a future date and time:")
                return None, None, None, missing_data
        elif Query.action == "train_delay":
            month = d.strftime("%B")
            day = d.day
            time = d.strftime("%H:%M:%S")
            return month, day, time, missing_data
        
        return None, None, None, missing_data
    except:
        missing_data.insert(0, "Sorry, the date you entered is invalid.")
        return None, None, None, missing_data