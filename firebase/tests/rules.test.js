// Firestore security rules on the emulator: npm test
import { after, before, beforeEach, test } from "node:test";
import fs from "node:fs";
import { assertFails, assertSucceeds, initializeTestEnvironment } from "@firebase/rules-unit-testing";
import { deleteDoc, doc, getDoc, serverTimestamp, setDoc, updateDoc } from "firebase/firestore";

const F = "farms/zaghouan-01";
let env, farmer, team, stranger, anon;

before(async () => {
  env = await initializeTestEnvironment({
    projectId: "demo-spg",
    firestore: { host: "127.0.0.1", port: 8085, rules: fs.readFileSync("firestore.rules", "utf8") },
  });
});
after(async () => env.cleanup());
beforeEach(async () => {
  await env.clearFirestore();
  await env.withSecurityRulesDisabled(async (c) => {
    const db = c.firestore();
    await setDoc(doc(db, F), { name: "Pilot", members: { farmerUid: "farmer", teamUid: "team" } });
    await setDoc(doc(db, `${F}/zones/1/state/current`), { fan_pct: 30 });
    await setDoc(doc(db, `${F}/zones/1/history/1000`), { t_mean: 26 });
    await setDoc(doc(db, `${F}/events/ev-1`), { type: "fan_stopped" });
    await setDoc(doc(db, `${F}/commands/old`), { type: "manual", status: "applied" });
  });
  farmer = env.authenticatedContext("farmerUid").firestore();
  team = env.authenticatedContext("teamUid").firestore();
  stranger = env.authenticatedContext("strangerUid").firestore();
  anon = env.unauthenticatedContext().firestore();
});

const manual = (uid, extra = {}) => ({
  type: "manual", uid, status: "pending", created_at: serverTimestamp(), zone: 1, mode: "MANUAL", fan_pct: 40, ...extra,
});
const auto = (uid) => ({ type: "manual", uid, status: "pending", created_at: serverTimestamp(), zone: 1, mode: "AUTO" });
const feedback = (uid, action, extra = {}) => ({
  type: "feedback", uid, status: "pending", created_at: serverTimestamp(), event_id: "ev-1", action, ...extra,
});
const cmd = (db, id = "c1") => doc(db, `${F}/commands/${id}`);

test("members read farm data; strangers and anonymous users do not", async () => {
  for (const p of [F, `${F}/zones/1/state/current`, `${F}/zones/1/history/1000`, `${F}/events/ev-1`, `${F}/commands/old`]) {
    await assertSucceeds(getDoc(doc(farmer, p)));
    await assertSucceeds(getDoc(doc(team, p)));
    await assertFails(getDoc(doc(stranger, p)));
    await assertFails(getDoc(doc(anon, p)));
  }
});

test("nobody writes state, history, events or the member list from the app", async () => {
  for (const db of [farmer, team, stranger, anon]) {
    await assertFails(setDoc(doc(db, `${F}/zones/1/state/current`), { fan_pct: 100 }));
    await assertFails(setDoc(doc(db, `${F}/zones/1/history/2000`), { t_mean: 1 }));
    await assertFails(setDoc(doc(db, `${F}/events/ev-2`), { type: "x" }));
    await assertFails(updateDoc(doc(db, F), { members: { strangerUid: "farmer" } }));
  }
});

test("only the farmer can command the fan", async () => {
  await assertSucceeds(setDoc(cmd(farmer), manual("farmerUid")));
  await assertSucceeds(setDoc(cmd(farmer, "c2"), auto("farmerUid")));
  await assertFails(setDoc(cmd(team), manual("teamUid")));
  await assertFails(setDoc(cmd(team, "c2"), auto("teamUid")));
  await assertFails(setDoc(cmd(stranger), manual("strangerUid")));
  await assertFails(setDoc(cmd(anon), manual("anon")));
});

test("malformed or forged manual commands are refused", async () => {
  await assertFails(setDoc(cmd(team), manual("farmerUid")));                                // team posing as the farmer
  await assertFails(setDoc(cmd(farmer), manual("teamUid")));                                // forged uid
  await assertFails(setDoc(cmd(farmer), manual("farmerUid", { fan_pct: 101 })));
  await assertFails(setDoc(cmd(farmer), manual("farmerUid", { fan_pct: -1 })));
  await assertFails(setDoc(cmd(farmer), manual("farmerUid", { fan_pct: "40" })));
  await assertFails(setDoc(cmd(farmer), manual("farmerUid", { mode: "OFF" })));
  await assertFails(setDoc(cmd(farmer), manual("farmerUid", { status: "applied" })));       // cannot pre-approve
  await assertFails(setDoc(cmd(farmer), manual("farmerUid", { created_at: new Date(4e12) }))); // cannot dodge the TTL
  await assertFails(setDoc(cmd(farmer), manual("farmerUid", { extra: 1 })));
});

test("the farmer acknowledges; team confirms or rejects but cannot acknowledge", async () => {
  await assertSucceeds(setDoc(cmd(farmer), feedback("farmerUid", "ack")));
  await assertSucceeds(setDoc(cmd(farmer, "c2"), feedback("farmerUid", "confirm")));
  await assertSucceeds(setDoc(cmd(team, "c3"), feedback("teamUid", "confirm")));
  await assertSucceeds(setDoc(cmd(team, "c4"), feedback("teamUid", "reject", { comment: "false alarm" })));
  await assertSucceeds(setDoc(cmd(team, "c5"), feedback("teamUid", "delivered")));
  await assertFails(setDoc(cmd(team, "c6"), feedback("teamUid", "ack")));
  await assertFails(setDoc(cmd(stranger, "c7"), feedback("strangerUid", "confirm")));
});

test("commands are immutable for clients", async () => {
  await assertFails(updateDoc(doc(farmer, `${F}/commands/old`), { status: "pending" }));
  await assertFails(deleteDoc(doc(farmer, `${F}/commands/old`)));
});

test("users manage only their own device tokens, never a role or phone", async () => {
  await assertSucceeds(setDoc(doc(farmer, "users/farmerUid"), { fcm_tokens: ["t1"], updated_at: serverTimestamp() }));
  await assertSucceeds(getDoc(doc(farmer, "users/farmerUid")));
  await assertFails(setDoc(doc(team, "users/farmerUid"), { fcm_tokens: ["evil"] }));
  await assertFails(getDoc(doc(team, "users/farmerUid")));
  await assertFails(setDoc(doc(farmer, "users/farmerUid"), { fcm_tokens: [], role: "farmer" }));
});

test("users choose the language of their pushes: English or Arabic only", async () => {
  const me = doc(farmer, "users/farmerUid");
  await assertSucceeds(setDoc(me, { fcm_tokens: ["t1"], lang: "ar", updated_at: serverTimestamp() }));
  await assertSucceeds(setDoc(me, { lang: "en", updated_at: serverTimestamp() }, { merge: true }));
  await assertFails(setDoc(me, { lang: "fr" }, { merge: true }));
  await assertFails(setDoc(me, { lang: 1 }, { merge: true }));
  await assertFails(setDoc(doc(team, "users/farmerUid"), { lang: "ar" }, { merge: true }));
});

test("camera images and the farm camera key are for members only, never written by the app", async () => {
  await env.withSecurityRulesDisabled(async (c) => {
    const db = c.firestore();
    await setDoc(doc(db, `${F}/zones/1/camera/latest`), { ts: "2026-11-20T10:00:00Z", jpeg: "x" });
    await setDoc(doc(db, `${F}/zones/1/media/ev-1`), { frame: "x", clip: [] });
    await setDoc(doc(db, `${F}/private/edge_lan`), { base_url: "http://192.168.43.10:8080", camera_token: "t".repeat(20) });
  });
  for (const p of [`${F}/zones/1/camera/latest`, `${F}/zones/1/media/ev-1`, `${F}/private/edge_lan`]) {
    await assertSucceeds(getDoc(doc(farmer, p)));
    await assertSucceeds(getDoc(doc(team, p)));
    await assertFails(getDoc(doc(stranger, p)));
    await assertFails(getDoc(doc(anon, p)));
    for (const db of [farmer, team, stranger, anon]) {
      await assertFails(setDoc(doc(db, p), { jpeg: "forged" }));
    }
  }
});

test("tomorrow's weather advisory is for members only, never written by the app", async () => {
  const p = `${F}/weather/current`;
  await env.withSecurityRulesDisabled(async (c) => {
    await setDoc(doc(c.firestore(), p), { date: "2026-11-22", t_min_c: 9, t_max_c: 18, advisories: ["cold"] });
  });
  await assertSucceeds(getDoc(doc(farmer, p)));
  await assertSucceeds(getDoc(doc(team, p)));
  await assertFails(getDoc(doc(stranger, p)));
  await assertFails(getDoc(doc(anon, p)));
  for (const db of [farmer, team, stranger, anon]) {
    await assertFails(setDoc(doc(db, p), { advisories: [] }));
  }
});
