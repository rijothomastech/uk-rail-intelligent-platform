// This is the main chatbot file

import SearchBar from "../components/SearchBar";
import Chat from "../components/Chat";
import Ticket from "../components/railTicket";
import { useState, useId, useEffect, useRef } from "react";
import { useSelector } from "react-redux";
import axios from 'axios';

const MainChatbot = () => {
  
  // states and consts
  const [userInput, setUserInput] = useState("");
  const [userID, setUserID] = useState("");
  const [loading, setLoading] = useState(false);
  const staff = useSelector((store) => store.staff);
  const [chats, setChats] = useState([{
    text : "Hi! I'm Cheep. How can I help you?",
    sender : "ai"
    }]);
  const voiceInputRef = useRef(false);
  const websocket = useRef(null);
  const id = useId();
  const endRef = useRef(null);
  
  // func to handle speech outputs
  const handleVoiceInputUpdate = (update) => {
    voiceInputRef.current = update;
  };
  // func dealing with speech synthesis
  const chatbotSpeak = (resp) => {
    if (!window.speechSynthesis) {
      return;
    };

    const reply = new SpeechSynthesisUtterance(resp);
    reply.lang = 'en-BG';
    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(reply);
  };

  const replaceSymbol = (text) => {
    const error = "â€“"
    const replacement = "-"
    return text.split(error).join(replacement)
  };

  // useEffect handling chatbot responses through WebSockets
  useEffect(()=>{

    setUserID(id);
    // open websocket connection
    websocket.current = new WebSocket(`ws://127.0.0.1:8000/ws/${id}`);
    websocket.current.onmessage = (event) => {
      
      // receive chatbot staged response
      const chatbotResponse = JSON.parse(event.data);

      // set loading to false
      setLoading(false)

      // simple string response
      if (typeof chatbotResponse === "string"){
        const cleaned = replaceSymbol(chatbotResponse)
        console.log(cleaned)
        const nextChatBot = {
          text : cleaned,
          sender : "ai"
        };
        setChats((chats) => [...chats, nextChatBot]);
      
      // object responses for showing mock train ticket
      } else if (typeof chatbotResponse === "object") {

        if (Object.keys(chatbotResponse).includes("outward")){
          // take the chatbot response and send it to Ticket
          const typeOut = chatbotResponse.outward.cheapest.type
          const originOut = chatbotResponse.outward.origin
          const destinationOut = chatbotResponse.outward.destination
          const dt = new Date(chatbotResponse.outward.departure_time)
          const dateOut = dt.toISOString().split('T')[0]
          const timeOut = chatbotResponse.outward.departure_time.split('T')[1].substring(0,5)
          const changesOut = chatbotResponse.outward.changes
          const priceOut = chatbotResponse.outward.cheapest.price

          const nextChatBot = {
          text : <Ticket
                  ticket_type = {typeOut}
                  origin = {originOut}
                  destination = {destinationOut}
                  date = {dateOut}
                  departure = {timeOut}
                  changes = {changesOut}
                  price = {priceOut}/>,
          sender : "ai"
          };
          setChats((chats) => [...chats, nextChatBot]);
        };

        if (Object.keys(chatbotResponse).includes("inward")) {
          const typeRet = chatbotResponse.inward.cheapest.type
          const originRet = chatbotResponse.inward.origin
          const destinationRet = chatbotResponse.inward.destination
          const dt = new Date(chatbotResponse.inward.departure_time)
          const dateRet = dt.toISOString().split('T')[0]
          const timeRet = chatbotResponse.inward.departure_time.split('T')[1].substring(0,5)
          const changesRet = chatbotResponse.inward.changes
          const priceRet = chatbotResponse.inward.cheapest.price

          const nextChatBot = {
          text : <Ticket
                  ticket_type = {typeRet}
                  origin = {originRet}
                  destination = {destinationRet}
                  date = {dateRet}
                  departure = {timeRet}
                  changes = {changesRet}
                  price = {priceRet}/>,
          sender : "ai"
          };
          setChats((chats) => [...chats, nextChatBot]);
        };
        // for displaying hyperlink to ticket purchasing site
        if (Object.keys(chatbotResponse).includes("LINK")) {
          console.log(chatbotResponse.LINK)
          const nextChatBot = {
          text : <a className="chat-bubble whitespace-pre-wrap wrap-break-word max-w-[75%]" href={chatbotResponse.LINK} target="_blank" rel="noopener noreferrer">LINK TO OPERATOR BOOKING SITE</a>,
          sender : "ai"
          };
          setChats((chats) => [...chats, nextChatBot]);
        };
      };
      // speech synthesis
      if (voiceInputRef.current === true && typeof chatbotResponse === "string") {
          chatbotSpeak(chatbotResponse);
          voiceInputRef.current = false;
        };
    };
    // close websockets connection
    websocket.current.onclose = () => {
      console.log("websocket disconnected...")
    };

    return () => {
      websocket.current.close()
    };
  
  }, []);

  // scoller to ensure page moves with the chat in a smooth way
  useEffect(()=>{
    endRef.current?.scrollIntoView({ behavior: 'smooth' }, [chats])
  })

  // func for adding user input to chat and making POST request
  const addChat = async (input) => {

    const prev = chats.slice(-1)

    const nextChatUser = {
      text : input,
      sender : "user"
    };
      
    setChats((chats) => [...chats, nextChatUser]);
    updateChat("");
    setLoading(true);
    // some additions to enhance NLP
    var add = ""
    if (prev[0].sender === "ai"){
      if (prev[0].text === 'Where are you travelling from?'){
        add+="from "
      }
      if (prev[0].text == 'Where are you travelling to?'){
        add+="to "
      }
      if (prev[0].text == 'What is the current delay?'){
        add+="train delay "
      }
      if (prev[0].text == 'If available, please enter your current delay in minutes:'){
        add+="mins"
      }
    };

    const payload = {};
    // send admin : true if staff logged-in
    if (typeof staff.staff === 'boolean'){
      payload.message = add + input
      payload.user_id = userID
      payload.admin = staff.staff
    } else { 
      payload.message = add + input
      payload.user_id = userID
    }
    try {
        await axios.post("http://127.0.0.1:8000/chat", payload, 
          {headers: {
            'Content-Type' : 'application/json; charset=utf-8'
          }}
        );
    } catch (err) {
        console.error(err)
      };
  };
  // updating the chat with the user message
  const updateChat = (userInput, val, e) => {  
    setUserInput((userInput) => val)
  };

  return (
    <>
      <div className="flex flex-col items-center content-start justify-self-center mt-[20vh]">
        <div className="text-center text-6xl">
            <span className="text-base-content">
                Cheep Train Queries
            </span>
        </div> 
          <Chat chats={chats}/>
          {loading && (
              <span className="loading loading-dots loading-lg"></span>          )}
        < div ref={endRef} />
        <div>
          <SearchBar userInput={userInput} updateChat={updateChat} addChat={addChat} voiceInputUpdate={handleVoiceInputUpdate}/>
        </div>
      </div>
    </>
  )
}

export default MainChatbot;