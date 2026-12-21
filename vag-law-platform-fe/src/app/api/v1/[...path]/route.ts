import { NextRequest, NextResponse } from "next/server";

export const dynamic = "force-dynamic";

/** httpOnly session cookie holding the backend access token. */
const SESSION_COOKIE = "vag_session";
const AUTH_ISSUING_PATHS = new Set(["auth/login", "auth/register"]);
const LOGOUT_PATH = "auth/logout";
// Mirrors the backend limit (MAX_UPLOAD_SIZE_MB, default 50) plus room for multipart framing.
const MAX_BODY_BYTES = (Number(process.env.MAX_UPLOAD_SIZE_MB ?? 50) + 1) * 1024 * 1024;

const HOP_BY_HOP_HEADERS = new Set([
  "connection",
  "expect",
  "content-encoding",
  "content-length",
  "cookie",
  "host",
  "keep-alive",
  "proxy-authenticate",
  "proxy-authorization",
  "te",
  "trailer",
  "transfer-encoding",
  "upgrade",
]);

type RouteContext = { params: Promise<{ path: string[] }> };

/** Seconds until the JWT's `exp`, used as the cookie lifetime. */
function tokenMaxAge(token: string): number | undefined {
  try {
    const payload = JSON.parse(Buffer.from(token.split(".")[1], "base64url").toString("utf8"));
    const seconds = Math.floor(Number(payload.exp) - Date.now() / 1000);
    return Number.isFinite(seconds) && seconds > 0 ? seconds : undefined;
  } catch {
    return undefined;
  }
}

/** Mark the cookie Secure when the browser reached us over HTTPS (directly or via a proxy). */
function isHttps(request: NextRequest): boolean {
  if (process.env.SESSION_COOKIE_SECURE) return process.env.SESSION_COOKIE_SECURE === "true";
  const forwarded = request.headers.get("x-forwarded-proto")?.split(",")[0]?.trim();
  return (forwarded ?? request.nextUrl.protocol.replace(":", "")) === "https";
}

function withSessionCookie(response: NextResponse, request: NextRequest, token: string | null) {
  const secure = isHttps(request);
  if (token) {
    response.cookies.set(SESSION_COOKIE, token, {
      httpOnly: true,
      secure,
      sameSite: "lax",
      path: "/",
      maxAge: tokenMaxAge(token),
    });
  } else {
    response.cookies.set(SESSION_COOKIE, "", {
      httpOnly: true,
      secure,
      sameSite: "lax",
      path: "/",
      maxAge: 0,
    });
  }
  return response;
}

async function proxy(request: NextRequest, context: RouteContext): Promise<Response> {
  const backendOrigin = process.env.BACKEND_INTERNAL_URL;
  if (!backendOrigin) {
    return Response.json({ detail: "BACKEND_INTERNAL_URL is not configured" }, { status: 503 });
  }

  const declaredLength = Number(request.headers.get("content-length") ?? 0);
  if (declaredLength > MAX_BODY_BYTES) {
    return Response.json({ detail: "Yêu cầu vượt quá dung lượng cho phép." }, { status: 413 });
  }

  const { path } = await context.params;
  const route = path.join("/");
  const base = backendOrigin.endsWith("/") ? backendOrigin : `${backendOrigin}/`;
  const target = new URL(`api/v1/${path.map(encodeURIComponent).join("/")}`, base);
  target.search = request.nextUrl.search;

  const requestHeaders = new Headers(request.headers);
  for (const header of HOP_BY_HOP_HEADERS) requestHeaders.delete(header);
  if (request.headers.get("content-length")) {
    requestHeaders.set("content-length", request.headers.get("content-length")!);
  }
  const session = request.cookies.get(SESSION_COOKIE)?.value;
  if (session && !requestHeaders.has("authorization")) {
    requestHeaders.set("authorization", `Bearer ${session}`);
  }

  let upstream: Response;
  try {
    const hasBody = request.method !== "GET" && request.method !== "HEAD";
    upstream = await fetch(target, {
      method: request.method,
      headers: requestHeaders,
      // Stream the body instead of buffering it (uploads can be tens of MB).
      body: hasBody ? request.body : undefined,
      redirect: "manual",
      cache: "no-store",
      ...(hasBody ? { duplex: "half" } : {}),
    } as RequestInit);
  } catch (error) {
    console.error("Backend request failed", { method: request.method, route, error });
    return Response.json({ detail: "Backend service is unavailable" }, { status: 502 });
  }

  if (route === LOGOUT_PATH) {
    // Drop the cookie even if the token had already expired upstream.
    return withSessionCookie(new NextResponse(null, { status: 204 }), request, null);
  }

  if (AUTH_ISSUING_PATHS.has(route) && upstream.ok) {
    const { access_token: token, ...body } = await upstream.json();
    return withSessionCookie(
      NextResponse.json(body, { status: upstream.status }),
      request,
      typeof token === "string" ? token : null,
    );
  }

  const responseHeaders = new Headers(upstream.headers);
  for (const header of HOP_BY_HOP_HEADERS) responseHeaders.delete(header);
  const response = new NextResponse(upstream.body, {
    status: upstream.status,
    statusText: upstream.statusText,
    headers: responseHeaders,
  });
  return upstream.status === 401 && session ? withSessionCookie(response, request, null) : response;
}

export const GET = proxy;
export const POST = proxy;
export const PUT = proxy;
export const PATCH = proxy;
export const DELETE = proxy;
