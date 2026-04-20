// parent chat component

import ChatUser from "./ChatUser";
import ChatAI from "./ChatAI";

const Chat = ({ chats }) => {

  return (
    <div className="mb-[5vh] mt-[10vh] max-w-[40vw]">
        {chats.map((chat, index) => chat.sender == "user" ? 
        (<ChatUser key={index} text={chat.text}/>) 
        :
         (<ChatAI key={index} text={chat.text}/>)
         )}
    </div>
  )
};

export default Chat;