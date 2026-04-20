import { createBrowserRouter } from "react-router-dom";
import {
    MainChatbot,
    OperationalStaffLoginPage,
    HomeLayoutPage,
    ErrorPage
} from './pages/index.js';
import { store } from "./store.js";
import { action as submitForm } from "./pages/OperationalStaffLoginPage.jsx";

export const router = createBrowserRouter([
    {
        path: '/',
        element: <HomeLayoutPage />,
        errorElement: <ErrorPage/>,
        children: [
            {
                index: true,
                element: <MainChatbot />
            },
            {
                path: '/OperationalStaffLoginPage',
                element: <OperationalStaffLoginPage />,
                action: submitForm(store),
            },
        ],
},
]);