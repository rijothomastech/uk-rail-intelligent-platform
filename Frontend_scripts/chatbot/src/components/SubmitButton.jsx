import { useNavigation } from "react-router-dom";

const SubmitButton = ({ text }) => {

    // states and constants
    const navigation = useNavigation();
    const isSubmitting = navigation.state === "submitting";

  return (
      <>
        <button disabled={isSubmitting}
        className="mt-[2vh] btn min-w-fit btn-xs sm:btn-sm md:btn-md lg:btn-lg w-inherit drop-shadow-xl border-2 border-orange-500" >
          {text}
          </button>
          {isSubmitting ? 
          (<></>)
          :
          ("")
          }
      </>
    )
};
export default SubmitButton;
