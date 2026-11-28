const DB = (() => {  // Flask에서 제공하는 DB를 localStorage로 구현한 것.
  const load = () => JSON.parse(localStorage.getItem("db") || '{"user":{}}');
  const save = (data) => localStorage.setItem("db", JSON.stringify(data));

  // ---------- 회원 ----------
  function getUser(id) {
    return load().user[id] ?? null; 
  }

  // ---------- 뽑기권 ----------
  function getTicket(id) {
    return getUser(id)?.ticket ?? 0;
  }

  function addTicket(id, amount = 1) {
    const data = load();
    if (!data.user[id]) return false;
    data.user[id].ticket = (data.user[id].ticket ?? 0) + amount;
    save(data);
    return true;
  }

  function useTicket(id) {
    const data = load();
    const user = data.user[id];
    if (!user || (user.ticket ?? 0) <= 0) return false;
    user.ticket -= 1;
    save(data);
    return true;
  }

  return { getUser, getTicket, addTicket, useTicket };
})();