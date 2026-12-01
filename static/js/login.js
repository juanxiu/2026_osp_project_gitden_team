const loginError = document.getElementById("login-error");

if (loginError) {
  const errorInputs = document.querySelectorAll(".auth-form .input--error");

  const clearError = () => {
    errorInputs.forEach((input) => {
      input.classList.remove("input--error");
      input.removeAttribute("aria-invalid");
      input.removeAttribute("aria-describedby");
    });
    loginError.hidden = true;
  };

  errorInputs.forEach((input) => input.addEventListener("input", clearError, { once: true }));
}
