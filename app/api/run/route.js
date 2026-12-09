import { NextResponse } from "next/server";
import { GoogleAuth } from "google-auth-library";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";
// Vercel: allow up to 60s for the agent round-trip (cold starts can be slow).
export const maxDuration = 60;
// Vercel: run close to Cloud Run (asia-northeast1 = Tokyo).
export const preferredRegion = "hnd1";

const AGENT_URL =
  process.env.AGENT_URL ||
  "https://leave-agent-1084201897893.asia-northeast1.run.app";
const APP_NAME = process.env.ADK_APP_NAME || "adk_agent";

// Cached across warm invocations; google-auth-library refreshes the ID token
// automatically before it expires, so no hourly manual refresh is needed.
let idTokenClientPromise = null;

function loadServiceAccount() {
  const raw = process.env.GOOGLE_SA_KEY;
  if (!raw) return null;
  const trimmed = raw.trim();
  // Accept either raw JSON or a base64-encoded JSON blob (safer for env vars).
  const text = trimmed.startsWith("{")
    ? trimmed
    : Buffer.from(trimmed, "base64").toString("utf8");
  return JSON.parse(text);
}

// True when running on a Google Cloud host that exposes the metadata server
// (Cloud Run sets K_SERVICE; GCE/GKE use GOOGLE_APPLICATION_CREDENTIALS).
function hasAmbientCredentials() {
  return Boolean(process.env.K_SERVICE || process.env.GOOGLE_APPLICATION_CREDENTIALS);
}

function getIdTokenClient() {
  if (!idTokenClientPromise) {
    const credentials = loadServiceAccount();
    let clientPromise = null;
    if (credentials) {
      // Explicit key (Vercel or any host): sign ID tokens with the service account.
      clientPromise = new GoogleAuth({ credentials }).getIdTokenClient(AGENT_URL);
    } else if (hasAmbientCredentials()) {
      // Cloud Run / GCE: use the platform service account via the metadata server.
      clientPromise = new GoogleAuth().getIdTokenClient(AGENT_URL);
    }
    idTokenClientPromise = Promise.resolve(clientPromise);
  }
  return idTokenClientPromise;
}

async function getAuthorizationHeader() {
  const client = await getIdTokenClient();
  if (client) {
    // The ID token audience must equal the Cloud Run service URL.
    const headers = await client.getRequestHeaders(AGENT_URL);
    const value =
      headers?.Authorization ??
      headers?.authorization ??
      (typeof headers?.get === "function" ? headers.get("Authorization") : undefined);
    if (value) return value;
    throw new Error("Failed to mint an ID token.");
  }
  // Local development fallback: a short-lived gcloud identity token.
  if (process.env.IDENTITY_TOKEN) {
    return `Bearer ${process.env.IDENTITY_TOKEN}`;
  }
  return null;
}

// Pull the last assistant text out of the ADK event stream.
function extractReply(events) {
  if (!Array.isArray(events)) return "";
  for (let i = events.length - 1; i >= 0; i -= 1) {
    const parts = events[i]?.content?.parts || [];
    const text = parts
      .filter((p) => typeof p.text === "string")
      .map((p) => p.text)
      .join("")
      .trim();
    if (text) return text;
  }
  return "";
}

export async function POST(request) {
  let authorization;
  try {
    authorization = await getAuthorizationHeader();
  } catch (err) {
    return NextResponse.json(
      { error: "Authentication failed.", detail: String(err?.message || err) },
      { status: 500 }
    );
  }
  if (!authorization) {
    return NextResponse.json(
      {
        error:
          "No credentials configured. Set GOOGLE_SA_KEY (recommended) or IDENTITY_TOKEN in the environment.",
      },
      { status: 500 }
    );
  }

  let payload;
  try {
    payload = await request.json();
  } catch {
    return NextResponse.json({ error: "Invalid JSON body." }, { status: 400 });
  }

  const message = (payload?.message || "").trim();
  if (!message) {
    return NextResponse.json({ error: "`message` is required." }, { status: 400 });
  }

  const userId = payload?.userId || "web_user";
  const sessionId = payload?.sessionId || crypto.randomUUID();
  const auth = { Authorization: authorization };

  // Best-effort session creation (ignored if it already exists).
  await fetch(`${AGENT_URL}/apps/${APP_NAME}/users/${userId}/sessions`, {
    method: "POST",
    headers: { ...auth, "Content-Type": "application/json" },
    body: JSON.stringify({ session_id: sessionId }),
    cache: "no-store",
  }).catch(() => {});

  let res;
  try {
    res = await fetch(`${AGENT_URL}/run`, {
      method: "POST",
      headers: { ...auth, "Content-Type": "application/json" },
      body: JSON.stringify({
        app_name: APP_NAME,
        user_id: userId,
        session_id: sessionId,
        new_message: { role: "user", parts: [{ text: message }] },
      }),
      cache: "no-store",
    });
  } catch (err) {
    return NextResponse.json(
      { error: "Could not reach the agent.", detail: String(err) },
      { status: 502 }
    );
  }

  const raw = await res.text();

  if (!res.ok) {
    const hint =
      res.status === 401 || res.status === 403
        ? "Cloud Run rejected the credentials. Check that the service account has roles/run.invoker on the service."
        : res.status === 504
          ? "The agent took too long to respond."
          : `The agent returned ${res.status}.`;
    return NextResponse.json(
      { error: hint, detail: raw.slice(0, 1500) },
      { status: res.status }
    );
  }

  let events;
  try {
    events = JSON.parse(raw);
  } catch {
    return NextResponse.json(
      { error: "The agent returned an unexpected response.", detail: raw.slice(0, 1500) },
      { status: 502 }
    );
  }

  return NextResponse.json({
    reply: extractReply(events) || "(The agent returned no text.)",
    sessionId,
  });
}
