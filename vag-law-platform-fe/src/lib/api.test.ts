import { afterEach, describe, expect, it, vi } from "vitest";
import { api, errorDetail, login } from "./api";

function mockFetch(status = 200, body: unknown = {}) {
  const fetchMock = vi.fn(
    async () =>
      new Response(status === 204 ? null : JSON.stringify(body), {
        status,
        headers: { "Content-Type": "application/json" },
      }),
  );
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

function sentHeaders(fetchMock: ReturnType<typeof mockFetch>): Headers {
  const init = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
  return new Headers(init[1].headers);
}

afterEach(() => vi.unstubAllGlobals());

describe("api", () => {
  it("labels string bodies as JSON", async () => {
    const fetchMock = mockFetch();
    await api("/x", { method: "POST", body: JSON.stringify({ a: 1 }) });
    expect(sentHeaders(fetchMock).get("content-type")).toBe("application/json");
  });

  it("lets the login form keep its form-urlencoded content type", async () => {
    // Regression: the form used to be sent labelled as JSON, so login always failed with 422.
    const fetchMock = mockFetch(200, { token_type: "bearer", user: {} });
    await login("a@example.vn", "secret");
    const [url, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe("/api/v1/auth/login");
    expect(init.body).toBeInstanceOf(URLSearchParams);
    expect(sentHeaders(fetchMock).has("content-type")).toBe(false);
  });

  it("does not label FormData uploads", async () => {
    const fetchMock = mockFetch();
    await api("/documents", { method: "POST", body: new FormData() });
    expect(sentHeaders(fetchMock).has("content-type")).toBe(false);
  });

  it("returns undefined for 204 and throws the API message otherwise", async () => {
    mockFetch(204);
    await expect(api("/x", { method: "DELETE" })).resolves.toBeUndefined();
    mockFetch(409, { detail: "Đang xử lý" });
    await expect(api("/x")).rejects.toThrow("Đang xử lý");
  });
});

describe("errorDetail", () => {
  it("joins FastAPI validation errors", () => {
    expect(errorDetail([{ msg: "Field required" }, { msg: "Too long" }])).toBe(
      "Field required; Too long",
    );
    expect(errorDetail("Plain")).toBe("Plain");
    expect(errorDetail({})).toBeUndefined();
  });
});
