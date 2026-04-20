// This file deals with operational staff login

import { Form, Link, redirect } from "react-router-dom";
import FormInputField from "../components/FormInputField";
import SubmitButton from "../components/SubmitButton";
import { toast } from "react-toastify";
import { loginStaff } from "../features/staffSlice";
import axios from "axios";
import Cookies from "js-cookie";
const LOGIN_URL = import.meta.env.VITE_LOGIN_API

// store action to login staff member
export const action = (store) => async ({ request }) => {
    
    const formData = await request.formData();
    const data = Object.fromEntries(formData);
    const newData = Object.assign({}, 
        { "username": data.Username,
            "password": data.Password});     
    
    try {
        const response = await axios.post(LOGIN_URL, newData, {
            headers: {
                "Content-Type": "application/json",
                "access-control-allow-origin": "*" 
            }
        });
        const resp = [response.data.status, data.Username]
        store.dispatch(loginStaff(resp));
        toast.success("Login successful! You can now ask for contingency information.");
        Cookies.set("username", data.Username, {expires: 7});
        return redirect("/");

    } catch (error) {
        console.log(error.message);
        toast.error("Are you an operational staff member?");
        return null;
    }    
    
};

const OperationalStaffLoginPage = () => {

  return (
      <>
      <div className="mt-[30vh]">
        <Form method="POST" className="flex flex-col justify-center items-center">
          <FormInputField type="username" label="Username" name="Username" defaultValue="username"/>
          <FormInputField type="password" label="Password" name="Password" defaultValue="secret"/>
          <SubmitButton className="btn min-w-fit" text="Login" type="submit"/>
        </Form>
        <p className="text-center p-4">
            Not Operational Staff?
        <Link to="/" className="ml-2 link-accent">
            Back to Chatbot
        </Link>
        </p>
      </div>
    </>
  )
}

export default OperationalStaffLoginPage;