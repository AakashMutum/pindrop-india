const origin = "https://aakashmutum.github.io"
const headers = {
  "access-control-allow-origin": origin,
  "access-control-allow-methods": "POST, OPTIONS",
  "access-control-allow-headers": "authorization, apikey, content-type",
  "access-control-max-age": "86400",
  "cache-control": "no-store",
  "x-content-type-options": "nosniff"
}

const json = (data: unknown, status = 200) => Response.json(data, { status, headers })

Deno.serve(async request => {
  if (request.method === "OPTIONS") return new Response(null, { headers })
  if (request.method !== "POST") return json(null, 405)
  if (request.headers.get("origin") && request.headers.get("origin") !== origin) return json(null, 403)
  if (Number(request.headers.get("content-length")) > 512) return json(null, 413)
  const body = await request.json().catch(() => null)
  if (!body || !["start","photo","guess"].includes(body.action)) return json(null, 400)
  const {action, token, turn, pin} = body
  if (action !== "start" && (typeof token !== "string" || !/^[a-f0-9-]{36}$/.test(token) ||
      !Number.isInteger(turn) || turn < 0 || turn > 4)) return json(null, 400)
  if (action === "guess" && (!Array.isArray(pin) || pin.length !== 2 || !pin.every(Number.isFinite) ||
      Math.abs(pin[0]) > 90 || Math.abs(pin[1]) > 180)) return json(null, 400)
  const secret = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!
  const rpc = await fetch(Deno.env.get("SUPABASE_URL") + "/rest/v1/rpc/pindrop_play", {
    method: "POST",
    headers: { "content-type": "application/json", apikey: secret, authorization: "Bearer " + secret },
    body: JSON.stringify(action === "start" ? {action} : {action, session_id:token, turn, pin:action === "guess" ? pin : null})
  })
  if (!rpc.ok) {
    console.error("Scoring RPC failed", rpc.status, (await rpc.json()).code)
    return json(null, 503)
  }
  const data = await rpc.json().catch(() => null)
  if (!data) return json(null, 410)
  if (action !== "photo") return json(data)
  if (!/^\d+$/.test(data)) return json(null, 502)
  const image = await fetch(origin + "/pindrop-india/photos/" + data.slice(-2) + "/" + data + ".jpg")
  if (!image.ok || !image.headers.get("content-type")?.startsWith("image/jpeg")) return json(null, 502)
  return new Response(image.body, {headers: {...headers, "content-type": "image/jpeg"}})
})
