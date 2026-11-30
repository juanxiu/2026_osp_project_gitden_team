(() => {
  const accounts = window.GitdenAccounts;
  const spin = document.querySelector(".roulette-button");
  const hint = document.querySelector("#roulette-hint");
  const memberName = document.querySelector(".header-user");
  const headerLogin = document.querySelector("#account-login");
  const logout = document.querySelector(".header-logout");
  const signInToSpin = document.querySelector(".roulette-login");
  const balance = document.querySelector("#roulette-balance");
  const count = document.querySelector("#ticketCount");
  const result = document.querySelector("#roulette-result");
  const heading = document.querySelector("#roulette-result-title");
  const message = document.querySelector("#roulette-result-message");
  const resultCount = document.querySelector("#roulette-result-balance strong");
  const roomLink = document.querySelector("#roulette-room-link");
  const illustrations = result.querySelectorAll("[data-result-art]");
  let member = null;
  let drawing = false;

  function refresh() {
    const previousId = member?.id;
    let notice;
    try {
      member = accounts.current();
      if (!member) {
        notice = "로그인하면 내 뽑기권을 확인할 수 있어요.";
      } else if (member.tickets === 0) {
        notice = "뽑기권을 모두 사용했어요. 다시 돌리려면 뽑기권 1장이 필요해요.";
      } else {
        notice = "한 번 돌릴 때 뽑기권 1장을 사용해요.";
      }
      signInToSpin.hidden = Boolean(member);
    } catch {
      member = null;
      notice = "뽑기권을 불러오지 못했어요. 브라우저 저장소 설정을 확인해 주세요.";
      signInToSpin.hidden = true;
    }
    if (member?.id !== previousId && result.open) result.close();
    memberName.textContent = member ? `${member.id}님` : "";
    memberName.hidden = !member;
    headerLogin.hidden = Boolean(member);
    logout.hidden = !member;
    balance.hidden = !member;
    count.textContent = resultCount.textContent = member?.tickets ?? "";
    spin.hidden = !member;
    spin.disabled = drawing || !member || member.tickets <= 0;
    hint.textContent = notice;
  }

  function showResult(id, remaining) {
    const reward = window.GitdenRoom.items.find((item) => item.id === id);
    roomLink.hidden = !reward;
    if (reward) {
      heading.textContent = `아이템 ‘${reward.name}’에 당첨됐어요!`;
      message.textContent = "내 아이템에 보관했어요. 내 방에 배치해 보세요.";
      roomLink.href = `character.html?item=${id}`;
    } else {
      heading.textContent = "아쉽게도 꽝이에요";
      message.textContent = "다음 도전에서 새로운 행운을 만나보세요.";
    }
    for (const figure of illustrations) {
      figure.hidden = figure.dataset.resultArt !== (id ?? "miss");
    }
    resultCount.textContent = remaining;
    result.showModal();
  }

  spin.addEventListener("click", async () => {
    if (drawing || result.open || !member || member.tickets <= 0) return;
    const userId = member.id;
    drawing = true;
    spin.disabled = true;
    try {
      const { reward, remaining } = await accounts.draw(userId);
      drawing = false;
      refresh();
      if (member?.id === userId) showResult(reward, remaining);
    } catch (error) {
      drawing = false;
      refresh();
      hint.textContent = error.message || "추첨을 완료하지 못했어요. 다시 시도해 주세요.";
    }
  });

  logout.addEventListener("click", async () => {
    try {
      await accounts.logout();
      refresh();
    } catch (error) {
      refresh();
      hint.textContent = error.message || "로그아웃하지 못했어요. 다시 시도해 주세요.";
    }
  });

  window.addEventListener("storage", refresh);
  window.addEventListener("pageshow", refresh);
  refresh();
})();
