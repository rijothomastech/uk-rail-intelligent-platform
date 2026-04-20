const FormInputField = ({ label, name, id, type, defaultValue }) => {
    return (
      <div className="text-base-content">
          <label className="form-control w-full max-w-xs mt-5 ">{label}</label>
          <input type={type} id={id} defaultValue={defaultValue} name={name} className="input input-bordered w-full max-w-xs mt-2"/>
      </div>
    )
  };
  
  export default FormInputField;
