// Component dealing with user chat input

import { useState, useEffect } from 'react'
import { FaMicrophone, FaMicrophoneSlash } from 'react-icons/fa';

const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
const recognition = SpeechRecognition ? new SpeechRecognition() : null

const SearchBar = ({ userInput, updateChat, addChat, voiceInputUpdate }) => {

  const [search, setSearch] = useState("");
  const [speaking, setSpeaking] = useState(false);
  const [theme, setTheme] = useState(() => localStorage.getItem("theme") || 'cupcake');
  
  // deals with theme colours
  useEffect(() => {
    const handleTheme = () => {
      const t = localStorage.getItem('theme') || 'cupcake';
      setTheme(t || 'cupcake');
    };

    window.addEventListener('storage', handleTheme);
    window.addEventListener('themeChanged', handleTheme);
    return () => {
      window.removeEventListener('storage', handleTheme);
      window.removeEventListener('themChanged', handleTheme);
    };
  }, []);

  // deals with speech to text
  const handleSpeechToText = () => {
    if (SpeechRecognition){
      
      recognition.lang = 'en-GB'
      recognition.interimResults = false;
      recognition.continuous = false;

      recognition.start();
      setSpeaking(true);

      recognition.onresult = (e) => {
        voiceInputUpdate(true)
        const t = e.results[0][0].transcript;
        updateChat(userInput, t);
        addChat(t);
        setSearch((search)=>t);
      };
      recognition.onerror = (e) => {
        console.error('speech-to-text error!');
        setSpeaking(false);
      };
      recognition.onend = () => {
        setSpeaking(false);
      };
    } else {
      alert("Your brower does not support speech recognition!");
    };
  };

  const handleEnter = (e) => {
    if (e.key === "Enter"){
      updateChat(userInput, search);
      addChat(e.currentTarget.value);
      setSearch((search)=>"");
    }; 
  };

  return (
    <div className="flex mb-[20vh]">
        <label className="flex input mt-[5vh] focus-within:border-orange-500 transition-colors">
        <svg className="h-[4vh] opacity-100" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><g strokeLinejoin="round" strokeLinecap="round" strokeWidth="2.5" fill="none" stroke="currentColor"><circle cx="11" cy="11" r="8"></circle><path d="m21 21-4.3-4.3"></path></g></svg>
        <input className="text-2xl flex-grow" id="search" type="search" value={search} required placeholder="Chat..." autoComplete='off' onKeyDown={handleEnter} onChange={(e)=>setSearch(e.target.value)}/>
        <button onClick={handleSpeechToText}>
            {speaking ?
            (<FaMicrophone size={24} color='orange'/>)
            :
            (theme === "cupcake" ? 
              (<FaMicrophoneSlash size={24} color='black'/>) 
              : 
              (<FaMicrophoneSlash size={24} color='white'/>)
            )
            }
        </button>
        </label>
    </div>
  )
}

export default SearchBar;