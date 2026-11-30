(() => {
  const signupTickets = 3;
  const wheel = ["tulip", null, "cushion", null, "window", null];
  const passwordIterations = 600000;

  function load() {
    try {
      const raw = localStorage.getItem("db");
      const db = raw === null ? {} : JSON.parse(raw);
      if (!db || typeof db !== "object" || Array.isArray(db)) throw new Error();
      db.user ??= {};
      if (typeof db.user !== "object" || Array.isArray(db.user)) throw new Error();
      return db;
    } catch {
      throw new Error("계정 정보를 불러오지 못했어요. 브라우저 저장소를 확인해 주세요.");
    }
  }

  function save(db) {
    try {
      localStorage.setItem("db", JSON.stringify(db));
    } catch {
      throw new Error("변경사항을 저장하지 못했어요. 다시 시도해 주세요.");
    }
  }

  // Serialize account changes across tabs before reading and replacing the shared db.
  function withLock(change) {
    if (!navigator.locks) {
      throw new Error("계정과 룰렛은 HTTPS 또는 localhost 주소에서 열어 주세요.");
    }
    return navigator.locks.request("gitden:accounts", change);
  }

  function hasUser(id) {
    return Object.hasOwn(load().user, id.trim());
  }

  function balance(user) {
    return Number.isSafeInteger(user.ticket) && user.ticket > 0 ? user.ticket : 0;
  }

  function current() {
    const id = localStorage.getItem("id");
    if (!id) return null;
    const users = load().user;
    if (!Object.hasOwn(users, id)) return null;
    const user = users[id];
    return { id, tickets: balance(user), owned: Array.isArray(user.roomItems) ? [...user.roomItems] : [] };
  }

  function hex(bytes) {
    return Array.from(bytes, byte => byte.toString(16).padStart(2, "0")).join("");
  }

  async function passwordHash(password, salt) {
    const saltBytes = Uint8Array.from(salt.match(/../g), pair => parseInt(pair, 16));
    const key = await crypto.subtle.importKey("raw", new TextEncoder().encode(password), "PBKDF2", false, ["deriveBits"]);
    const bits = await crypto.subtle.deriveBits(
      { name: "PBKDF2", hash: "SHA-256", salt: saltBytes, iterations: passwordIterations }, key, 256
    );
    return hex(new Uint8Array(bits));
  }

  async function credentials(password) {
    if (!window.isSecureContext || !crypto.subtle) {
      throw new Error("회원가입과 로그인은 HTTPS 또는 localhost 주소에서 열어 주세요.");
    }
    const salt = hex(crypto.getRandomValues(new Uint8Array(16)));
    return { salt, hash: await passwordHash(password, salt) };
  }

  async function register({ id, password, email, phone }) {
    id = id.trim();
    if (!/^[A-Za-z0-9_]{4,20}$/.test(id)) throw new Error("아이디는 영문, 숫자, 밑줄로 4~20자 입력해 주세요.");
    if (password.length < 15 || password.length > 64) throw new Error("비밀번호는 15~64자로 입력해 주세요.");
    email = email.trim();
    if (!email) throw new Error("이메일을 입력해 주세요.");
    const credential = await credentials(password);
    return withLock(() => {
      const db = load();
      if (Object.hasOwn(db.user, id)) throw new Error("이미 사용 중인 아이디예요.");
      db.user = { ...db.user, [id]: {
        id, credential, email, phone: phone?.trim() || "", ticket: signupTickets, signupGiftPending: true,
      } };
      save(db);
    });
  }

  async function login(id, password) {
    id = id.trim();
    return withLock(async () => {
      const db = load();
      const user = Object.hasOwn(db.user, id) ? db.user[id] : null;
      const match = user && password && (user.credential
        ? await passwordHash(password, user.credential.salt) === user.credential.hash
        : typeof user.pw === "string" && password === user.pw);
      if (!match) throw new Error("아이디 또는 비밀번호가 맞지 않아요.");
      if (!user.credential) {
        // Older team demo accounts use pw. Preserve their existing ticket balance.
        const credential = await credentials(password);
        const fresh = load();
        fresh.user[id].credential = credential;
        delete fresh.user[id].pw;
        save(fresh);
      }
      const showSignupGift = user.signupGiftPending === true;
      const previousId = localStorage.getItem("id");
      localStorage.setItem("id", id);
      if (showSignupGift) {
        try {
          const fresh = load();
          delete fresh.user[id].signupGiftPending;
          save(fresh);
        } catch (error) {
          if (previousId === null) localStorage.removeItem("id");
          else localStorage.setItem("id", previousId);
          throw error;
        }
      }
      return { id, showSignupGift };
    });
  }

  function logout() {
    localStorage.removeItem("id");
  }

  function draw(expectedUserId) {
    return withLock(() => {
      const id = localStorage.getItem("id");
      if (!id || id !== expectedUserId) throw new Error("로그인한 계정을 확인한 뒤 다시 시도해 주세요.");
      const db = load();
      if (!Object.hasOwn(db.user, id)) throw new Error("로그인이 필요해요.");
      const user = db.user[id];
      const tickets = balance(user);
      if (!tickets) throw new Error("남은 뽑기권이 없어요.");
      const reward = wheel[Math.floor(Math.random() * wheel.length)];
      if (reward) {
        const owned = Array.isArray(user.roomItems) ? user.roomItems : [];
        if (!owned.includes(reward)) user.roomItems = [...owned, reward];
      }
      user.ticket = tickets - 1;
      // A rejected write cannot spend a ticket without also saving the reward.
      save(db);
      return { reward, remaining: user.ticket };
    });
  }

  window.GitdenAccounts = { hasUser, current, register, login, logout, draw };
})();
