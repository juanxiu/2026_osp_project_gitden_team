(() => {
  const banner = document.querySelector(".signup-gift");
  banner.hidden = banner.dataset.showGift !== "yes";
  window.addEventListener("pagehide", () => { banner.hidden = true; });
})();
