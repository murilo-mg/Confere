const enc = new TextEncoder();
const cookie = "__Host-confere";
const lifetime = 3600;
const attributes = "; HttpOnly; Secure; SameSite=Strict; Path=/; Max-Age=";
function reply(status, body = "", type = "text/plain", extra = {}) {
  return new Response(body, {
    status,
    headers: {
      "Content-Type": type + "; charset=utf-8",
      "Cache-Control": "private, no-store",
      "Content-Security-Policy":
        "default-src 'none'; style-src 'self'; script-src 'self'; img-src data:; connect-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'; object-src 'none'",
      "Referrer-Policy": "same-origin",
      "X-Frame-Options": "DENY",
      "X-Content-Type-Options": "nosniff",
      "X-Robots-Tag": "noindex, nofollow",
      "Cross-Origin-Resource-Policy": "same-origin",
      "Cross-Origin-Opener-Policy": "same-origin",
      "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
      ...extra,
    },
  });
}
function redirect(value) {
  return reply(303, "", "text/plain", {
    Location: "/",
    "Set-Cookie": cookie + "=" + value + attributes + (value ? lifetime : 0),
  });
}
const hex = (buf) =>
  Array.from(new Uint8Array(buf), (b) => b.toString(16).padStart(2, "0")).join(
    "",
  );
async function mac(env, message, signature) {
  const key = await crypto.subtle.importKey(
    "raw",
    enc.encode(env.SESSION_KEY),
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["sign", "verify"],
  );
  if (signature)
    return crypto.subtle.verify(
      "HMAC",
      key,
      Uint8Array.from(signature.match(/../g), (x) => parseInt(x, 16)),
      enc.encode(message),
    );
  return hex(await crypto.subtle.sign("HMAC", key, enc.encode(message)));
}
async function valid(req, env, now) {
  const value = (req.headers.get("Cookie") || "")
    .split(";")
    .map((x) => x.trim())
    .find((x) => x.startsWith(cookie + "="))
    ?.slice(cookie.length + 1);
  if (!/^[01]\.[0-9]{10}\.[a-f0-9]{64}$/.test(value)) return false;
  const [id, expires, sig] = value.split(".");
  return (
    Number(expires) > now &&
    Number(expires) <= now + lifetime &&
    (await mac(env, id + "." + expires + "." + env["ACCESS_" + id], sig))
  );
}
export default {
  async fetch(req, env) {
    const url = new URL(req.url),
      path = url.pathname;
    if (
      url.protocol !== "https:" ||
      url.host !== env.HOST ||
      !env.SESSION_KEY ||
      !env.ACCESS_0 ||
      !env.ACCESS_1
    )
      return reply(403);
    const now = Math.floor(Date.now() / 1000);
    if (req.method === "POST") {
      if (req.headers.get("Origin") !== url.origin) return reply(403);
      if (path === "/sair") return redirect("");
      if (
        path !== "/entrar" ||
        req.headers.get("content-type") !==
          "application/x-www-form-urlencoded" ||
        !/^\d{1,3}$/.test(req.headers.get("content-length"))
      )
        return reply(400);
      const code = new URLSearchParams(await req.text()).get("codigo") || "";
      const digest = hex(
        await crypto.subtle.digest("SHA-256", enc.encode(code)),
      );
      const id = [env.ACCESS_0, env.ACCESS_1].indexOf(digest);
      if (!/^[A-Za-z0-9_-]{43}$/.test(code) || id < 0)
        return reply(
          200,
          assets["/login.html"].replace(
            "<!--error-->",
            '<p role="alert" id="error">Código inválido. Confira e tente novamente.</p>',
          ),
          "text/html",
        );
      const message = id + "." + (now + lifetime);
      return redirect(message + "." + (await mac(env, message + "." + digest)));
    }
    if (req.method !== "GET") return reply(405);
    if (path === "/style.css") return reply(200, assets[path], "text/css");
    if (!(await valid(req, env, now)))
      return path === "/"
        ? reply(200, assets["/login.html"], "text/html")
        : reply(401, "Acesso restrito.");
    if (path === "/")
      return reply(
        200,
        assets["/index.html"].replace(
          "<head>",
          '<head><meta name="session" content="private">',
        ),
        "text/html",
      );
    if (path.endsWith(".mjs") && Object.hasOwn(assets, path))
      return reply(200, assets[path], "text/javascript");
    return reply(404);
  },
};
