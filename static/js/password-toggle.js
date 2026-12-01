document.querySelectorAll(".pw-toggle").forEach((button) => {
  const input = document.getElementById(button.getAttribute("aria-controls"));
  const icon = button.querySelector("img");

  button.addEventListener("click", () => {
    const show = input.type === "password";
    input.type = show ? "text" : "password";
    icon.src = show ? button.dataset.iconShow : button.dataset.iconHide;
    button.setAttribute("aria-pressed", String(show));
    button.setAttribute("aria-label", show ? "비밀번호 숨기기" : "비밀번호 보기");
  });
});
