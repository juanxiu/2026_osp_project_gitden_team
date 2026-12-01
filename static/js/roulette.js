(() => {
  const spin = document.querySelector(".roulette-button");
  const hint= document.querySelector('.roulette-hint');
  const originalButtonText = spin.textContent;
  const originalHintText = hint.textContent;
  const wheelImage = document.querySelector("#rouletteWheel");

  const result = document.querySelector("#roulette-result");
  const heading = document.querySelector("#roulette-result-title");
  const message = document.querySelector("#roulette-result-message");
  const illustrations = result.querySelectorAll("[data-result-art]");
  const ticketCount = document.querySelector("#ticketCount");

  // backend/roulette/routes.py 의 WHEEL 과 칸 순서가 같아야 한다. (서버가 칸 번호 index 를 돌려줌)
  const wheel = ["튤립 화분", null, "포근방석", null, "햇살창문", null];
  const artByReward = {"튤립 화분": "tulip", "포근방석": "cushion", "햇살창문": "window"};
  const SLICE = 360 / wheel.length; 
  let rotation = 0; 
  let needLogin = false;

  /* 룰렛 회전 함수 */
  function startSpinning() {
    spin.disabled = true;
    spin.textContent = '룰렛이 돌아가고 있어요...';
    hint.textContent = '잠시만 기다려 주세요. 곧 결과가 나와요!';
  }
  function stopSpinning() {
    spin.disabled = false;
    spin.textContent = originalButtonText;
    hint.textContent = originalHintText;
  }

  /* 남은 뽑기권 숫자 바꾸기 */
  function updateTicketCount(count) {
    ticketCount.textContent = count;
  }

  /* 결과 팝업 함수 */
  function showResult(reward) {  
    const illustration = reward ? artByReward[reward] : "miss";
    heading.textContent = reward ? `아이템 ‘${reward}’에 당첨됐어요!` : "아쉽게도 꽝이에요";
    message.textContent = reward
      ? "캐릭터 꾸미기에 사용할 수 있는 아이템이에요."
      : "다음 도전에서 새로운 행운을 만나보세요.";
    for (const figure of illustrations) {
      figure.hidden = figure.dataset.resultArt !== illustration;
    }
    result.showModal();
  }

  /* 뽑기권 체크 팝업 함수 */
  function showNoTicket() {
    heading.textContent = "뽑기권이 없어요";
    message.textContent = "리뷰를 작성하면 뽑기권을 받을 수 있어요!";
    for (const figure of illustrations) {
      figure.hidden = true; 
    }
    result.showModal();
  }

  /* 로그인 체크 팝업 함수 */
  function showLoginRequired() {
    heading.textContent = "로그인이 필요해요";
    message.textContent = "로그인을 필요로 하는 활동입니다.";
    for (const figure of illustrations) {
      figure.hidden = true;
    }
    needLogin = true;
    result.showModal();
  }


  result.addEventListener("close", () => {
    stopSpinning();

    if (needLogin) {
      needLogin = false;
      location.href = spin.dataset.loginUrl;   // 템플릿의 data-login-url (로그인 화면)
    }
  });

  spin.addEventListener("click", async () => {
    /* 서버에 요청 -> (서버) 로그인 확인, 뽑기권 차감, 결과 뽑기 -> 회전 -> 결과 팝업 */
    spin.disabled = true;
    let response, data;
    try {
      response = await fetch(spin.dataset.spinUrl, { method: "POST" });   // /api/roulette/spin
      data = await response.json();
    } catch (error) {
      console.error(error);
      spin.disabled = false;
      alert("잠시 후 다시 시도해 주세요.");
      return;
    }

    if (response.status === 401) { showLoginRequired(); return; }
    if (response.status === 400) { updateTicketCount(data.tickets ?? 0); showNoTicket(); return; }

    updateTicketCount(data.tickets);
    startSpinning();

    const index = data.index;          // 서버가 뽑은 칸 번호
    const reward = wheel[index];

    const target = (360 - index * SLICE) % 360; 
    const jitter = (Math.random() - 0.5) * 40;
    const current = rotation % 360;
    let delta = target + jitter - current;
    if (delta < 0) delta += 360;
    rotation += 360 * 3 + delta;

    wheelImage.style.transform = `rotate(${rotation}deg)`;
    wheelImage.addEventListener("transitionend", () => showResult(reward), { once: true });
  });

})();
