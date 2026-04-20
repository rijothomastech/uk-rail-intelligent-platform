import { createSlice } from "@reduxjs/toolkit";
import { toast } from "react-toastify";

const initialState = {
    staff : undefined,
    user : undefined
};

// reducers to deal with admin login action by storing database bearer token
// as "staff" in state store.
const staffSlice = createSlice({

    name: "staff",
    initialState,
    reducers: {
        loginStaff: (state, action) => {
            const accepted = action.payload[0];
            const username = action.payload[1];
            if(accepted === true){
                state.staff = accepted;
                state.user = username;
            } else {
                state.staff = undefined;
                state.user = undefined;
            }
        },
        logoutStaff: (state) => {
            state.staff = undefined;
            state.user = undefined;
            toast.success("You've logged out!");
        },
    },
});

export const { loginStaff, logoutStaff } = staffSlice.actions;
export default staffSlice.reducer;