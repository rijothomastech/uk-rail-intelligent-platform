import { Link, useRouteError } from "react-router-dom";
import notFound from '../assets/404.svg';

const Error = () => {

    const error = useRouteError();

    const handleClick = () => {
        return window.history.back();
    };

    return (
        <>
            {error.status === 404 ?
            (<div className="flex flex-col items-center justify-center">
                <img src={notFound} alt="404" />
                <h4 >Sorry, the resource you requested is no longer available...</h4>
                <button className="btn min-w-fit">
                    <Link to='/'>Back Home</Link>
                </button>
            </div>)
            :
            (<div className="flex flex-col items-center justify-center">
                <img src={notFound} alt="Error" />
                <h4 >Oops, something went wrong. Try refreshing the page.</h4>
                <button className="btn min-w-fit" onClick={handleClick}>
                    Refresh Page
                </button>
            </div>)
            }
        </>
    )
};

export default Error;