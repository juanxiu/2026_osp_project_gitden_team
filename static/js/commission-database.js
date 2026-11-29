const CommissionDB = (() => {
  const load = () => {
    const data = JSON.parse(localStorage.getItem("db") || '{"user":{}}');
    data.user ??= {};
    data.commission ??= {}; 
    return data;
  };
  
  const save = (data) => localStorage.setItem("db", JSON.stringify(data));

  // ---------- 회원 ---------- 
  function getUser(userId) {
    return load().user[userId] ?? null;
  }

  // ---------- 커미션 요청 ---------- 
  function insertCommission(userId, data) {
    const db = load();
    if (!db.user[userId]) return false;

    const commissionId = String(Date.now());
    db.commission[commissionId] = { 
        userId, 
        productId: data.productId,
        sellerId: data.sellerId,
        message: data.message,
        images: data.images ?? [], 
        createdAt: new Date().toISOString(),
    };

    try {
      save(db);
    } catch (error) { 
      console.error(error);
      return false;
    }
    return true;
  }

  function getCommissions(userId) {
    return Object.values(load().commission).filter((c) => c.userId === userId);
  }

  return { getUser, insertCommission, getCommissions };
})();
