(() => {
  const spin = document.querySelector(".roulette-button");
  const result = document.querySelector("#roulette-result");
  const heading = document.querySelector("#roulette-result-title");
  const message = document.querySelector("#roulette-result-message");
  const roomLink = document.querySelector("#roulette-room-link");
  const illustrations = result.querySelectorAll("[data-result-art]");
  const wheel = ["tulip", null, "cushion", null, "window", null];

  spin.addEventListener("click", () => {
    const id = wheel[Math.floor(Math.random() * wheel.length)];
    const reward = window.GitdenRoom.items.find((item) => item.id === id);
    roomLink.hidden = !reward;
    if (reward) {
      const saved = window.GitdenRoom.award(id);
      heading.textContent = `아이템 ‘${reward.name}’에 당첨됐어요!`;
      message.textContent = saved
        ? "내 아이템에 보관했어요. 캐릭터 방에 배치해 보세요."
        : "이 브라우저에 당첨 아이템을 저장하지 못했어요.";
      roomLink.href = saved ? `character.html?item=${id}` : "character.html";
    } else {
      heading.textContent = "아쉽게도 꽝이에요";
      message.textContent = "다음 도전에서 새로운 행운을 만나보세요.";
    }
    for (const figure of illustrations) {
      figure.hidden = figure.dataset.resultArt !== (id ?? "miss");
    }
    result.showModal();
  });
})();
