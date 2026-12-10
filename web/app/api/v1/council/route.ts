import { NextRequest } from "next/server";

export const dynamic = "force-dynamic";

export async function POST(request: NextRequest) {
  const base = (process.env.API_URL || process.env.NEXT_PUBLIC_API_URL || "https://ai-council-api-rqsy.onrender.com").replace(/\/+$/, "");
  try {
    const upstream = await fetch(`${base}/api/v1/council`, {
      method: "POST",
      headers: {
        "content-type": request.headers.get("content-type") || "application/json",
        "accept": request.headers.get("accept") || "text/event-stream",\n        ...(process.env.COUNCIL_GATEWAY_SECRET ? { "x-council-gateway-key": process.env.COUNCIL_GATEWAY_SECRET } : {}),
      },
      body: await request.arrayBuffer(),
      cache: "no-store",
      signal: request.signal,
    });
    const headers = new Headers();
    headers.set("content-type", upstream.headers.get("content-type") || "application/json");
    headers.set("cache-control", upstream.headers.get("cache-control") || "no-store");
    const buffering = upstream.headers.get("x-accel-buffering");
    if (buffering) headers.set("x-accel-buffering", buffering);
    return new Response(upstream.body, { status: upstream.status, headers });
  } catch {
    return Response.json({ detail: "The AI Council API could not be reached from the web server." }, { status: 502 });
  }
}

export async function OPTIONS() {
  return new Response(null, { status: 204 });
}
