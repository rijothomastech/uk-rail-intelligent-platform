// user chat component

const ChatUser = ({ text }) => {

    const currentTime = () => {
        const d = new Date()
        var h = d.getHours().toString();
        var m = d.getMinutes().toString().padStart(2,'0');

        var t = `${h}:${m}`
        return t
    };

  return (
    <div>
        <div className="chat chat-start">
            <div className="chat-image avatar">
                <div className="w-10 rounded-full">
                <img
                    alt="User"
                    src="src/assets/user_circle.png" />
                </div>
            </div>
            <div className="chat-header">
                <time className="text-xs opacity-50">{currentTime()}</time>
            </div>
            <div className="chat-bubble whitespace-pre-wrap wrap-break-word max-w-[75%]">{text}</div>
        </div>
    </div>
  )
}

export default ChatUser;



