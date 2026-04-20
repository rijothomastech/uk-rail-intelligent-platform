// Component used to display a mock UK rail ticket

import { useState, useEffect } from 'react';

const Ticket = ({ ticket_type, origin, destination, date, departure, changes, price }) => {
    const [theme, setTheme] = useState(() => localStorage.getItem("theme") || 'cupcake');
      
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

  return (
    <>
    {theme === "cupcake" ?
    (<div className="w-full max-w-md bg-orange-50 border-2 border-black-200 rounded-xl shadow-lg">
        <div className="flex justify-between text-sm md:text-base font-bold rounded-tl-xl rounded-tr-xl text-black-900 border-b-2 p-3 bg-orange-400">
        <span>{ticket_type}</span>
        </div>
        <div className="mt-4 space-y-1 text-xs md:text-sm text-base-900 mb-2">
        <p><strong className="ml-5 pr-5">From:</strong><strong>{origin}</strong></p>
        <p><strong className="ml-5 pr-5">To:</strong><strong>{destination}</strong></p>
        <p><strong className="ml-5 pr-5">Date:</strong><strong>{date}</strong></p>
        <p><strong className="ml-5 pr-5">Departure:</strong><strong>{departure}</strong></p>
        <p><strong className="ml-5 pr-5">Changes:</strong><strong>{changes}</strong></p>
        </div>
        <div className="pl-3 pr-3 pb-3 pt-1 border-t-2 rounded-bl-xl rounded-br-xl bg-orange-400">
            <div className="ml-35 flex flex-row">
                <p className="text-sm md:text-base font-bold text-black-900">
                    <strong className="pr-2">Price:</strong>{price}
                </p>
            </div>
            <div className="text-[10px] md:text-xs text-base text-right">
            Valid only with reservation · Non-refundable
            </div>
        </div>
  </div>)
    :
    ( <div className="w-full max-w-md bg-orange-50 border-2 border-black-200 rounded-xl shadow-lg">
        <div className="flex justify-between text-sm md:text-base font-bold rounded-tl-xl rounded-tr-xl text-black-900 border-b-2 p-3 bg-orange-400">
        <span>{ticket_type}</span>
        </div>
        <div className="mt-4 space-y-1 text-xs md:text-sm text-black dark:text-base-900 mb-2">
        <p><strong className="ml-5 pr-5">From:</strong><strong>{origin}</strong></p>
        <p><strong className="ml-5 pr-5">To:</strong><strong>{destination}</strong></p>
        <p><strong className="ml-5 pr-5">Date:</strong><strong>{date}</strong></p>
        <p><strong className="ml-5 pr-5">Departure:</strong><strong>{departure}</strong></p>
        <p><strong className="ml-5 pr-5">Changes:</strong><strong>{changes}</strong></p>
        </div>
        <div className="pl-3 pr-3 pb-3 pt-1 border-t-2 rounded-bl-xl rounded-br-xl bg-orange-400">
            <div className="ml-35 flex flex-row">
                <p className="text-sm md:text-base font-bold text-black-900">
                    <strong className="pr-2">Price:</strong>{price}
                </p>
            </div>
            <div className="text-[10px] md:text-xs text-base text-right">
            Valid only with reservation · Non-refundable
            </div>
        </div>
  </div>)
    }
      
</>
  )
};

export default Ticket;
