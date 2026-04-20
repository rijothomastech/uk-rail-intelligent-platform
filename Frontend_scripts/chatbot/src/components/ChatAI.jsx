// AI chat component

const ChatAI = ({ text }) => {

  const currentTime = () => {
    const d = new Date()
    var h = d.getHours().toString();
    var m = d.getMinutes().toString().padStart(2,'0');
    var t = `${h}:${m}`
    return t
  };

  return (
    <>
      <div className="chat chat-end">
            <div className="chat-image avatar">
                <div className="w-10 rounded-full">
                <img
                    alt="CHEEP"
                    src="src/assets/cheep-modified.jpeg"/>
                </div>
            </div>
            <div className="chat-header">
                Cheep
                <time className="text-xs opacity-50">{currentTime()}</time>
            </div>
            {typeof text === 'string' ?
            (<div className="chat-bubble whitespace-pre-wrap wrap-break-word max-w-[75%]">{text}</div>)
            :
            (<div className="w-full flex justify-end">{text}</div>)}
        </div>
    </>
  )
}

export default ChatAI;
