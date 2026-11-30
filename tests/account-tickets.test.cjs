const assert = require("node:assert/strict");
const { webcrypto } = require("node:crypto");
const { readFileSync } = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const source = readFileSync(path.join(__dirname, "../static/js/account-store.js"), "utf8");
function fixture() {
  let queued = Promise.resolve();
  const entries = new Map();
  const storage = {
    getItem: key => entries.get(key) ?? null,
    setItem: (key, value) => entries.set(key, value),
    removeItem: key => entries.delete(key),
  };
  const locks = {
    request(name, work) {
      assert.equal(name, "gitden:accounts");
      const result = queued.then(work);
      queued = result.catch(() => {});
      return result;
    },
  };
  function tab(random = Math.random) {
    const window = { isSecureContext: true };
    const math = Object.create(Math, { random: { value: random } });
    vm.runInNewContext(source, { window, crypto: webcrypto, TextEncoder, navigator: { locks }, localStorage: storage, Math: math });
    return window.GitdenAccounts;
  }
  return { storage, tab };
}

const signup = { id: "maker1", password: "a-sample-password", email: "maker@example.test" };

test("only the first successful login after signup gets the gift announcement, even across tabs", async () => {
  const { tab } = fixture();
  const a = tab();
  const b = tab();
  await a.register(signup);
  await assert.rejects(b.login(signup.id, "wrong password"));
  const logins = await Promise.all([a.login(signup.id, signup.password), b.login(signup.id, signup.password)]);
  assert.equal(logins.filter(result => result.showSignupGift).length, 1);
  assert.equal(a.current().tickets, 3);
  b.logout();
  assert.equal((await b.login(signup.id, signup.password)).showSignupGift, false);
  await a.register({ ...signup, id: "maker2" });
  assert.equal((await a.login("maker2", signup.password)).showSignupGift, true);
});

test("only a successful new registration grants 3; wins, misses and repeat wins all cost 1", async () => {
  const { storage, tab } = fixture();
  const rolls = [0, 0.2, 0];
  let rollCount = 0;
  const account = tab(() => rolls[rollCount++]);
  await assert.rejects(account.draw(signup.id));
  await Promise.all([
    account.register(signup),
    account.register({ ...signup, id: "maker2" }),
  ]);
  assert.equal(account.current(), null);
  await assert.rejects(account.login(signup.id, "wrong password"));
  await account.login(signup.id, signup.password);
  assert.equal(account.current().tickets, 3);
  for (const [reward, remaining] of [["tulip", 2], [null, 1], ["tulip", 0]]) {
    const result = await account.draw(signup.id);
    assert.equal(result.reward, reward);
    assert.equal(result.remaining, remaining);
  }
  assert.deepEqual([...account.current().owned], ["tulip"]);
  await assert.rejects(account.draw(signup.id), /뽑기권/);
  assert.equal(rollCount, 3);
  account.logout();
  await assert.rejects(account.register(signup), /아이디/);
  await account.login(signup.id, signup.password);
  assert.equal(tab().current().tickets, 0);
  await account.login("maker2", signup.password);
  assert.equal(account.current().tickets, 3);
  await assert.rejects(account.draw(signup.id));
  assert.equal(account.current().tickets, 3);
  assert.equal(storage.getItem("db").includes(signup.password), false);
});

test("two tabs can spend the last ticket only once; failed writes commit neither debit nor item", async () => {
  const { storage, tab } = fixture();
  storage.setItem("db", JSON.stringify({ user: { a: { ticket: 1 } }, commission: { existing: {} } }));
  storage.setItem("id", "a");
  const a = tab(() => 0);
  const b = tab(() => 2 / 6);
  const originalSave = storage.setItem;
  storage.setItem = () => { throw new Error("full"); };
  await assert.rejects(a.draw("a"), /저장/);
  assert.equal(a.current().tickets, 1);
  assert.deepEqual([...a.current().owned], []);
  storage.setItem = originalSave;
  const outcomes = await Promise.allSettled([a.draw("a"), b.draw("a")]);
  assert.equal(outcomes.filter(outcome => outcome.status === "fulfilled").length, 1);
  assert.equal(b.current().tickets, 0);
  assert.equal(b.current().owned.length, 1);
  assert.deepEqual(JSON.parse(storage.getItem("db")).commission, { existing: {} });
});

test("logging into an older account preserves its balance and grants no retroactive tickets", async () => {
  const { storage, tab } = fixture();
  storage.setItem("db", JSON.stringify({ user: { older: { pw: "old", ticket: 2 }, empty: { pw: "old" } } }));
  const account = tab();
  assert.equal((await account.login("older", "old")).showSignupGift, false);
  assert.equal(account.current().tickets, 2);
  assert.equal(Object.hasOwn(JSON.parse(storage.getItem("db")).user.older, "pw"), false);
  await account.login("empty", "old");
  assert.equal(account.current().tickets, 0);
  await assert.rejects(account.draw("empty"), /뽑기권/);
});
