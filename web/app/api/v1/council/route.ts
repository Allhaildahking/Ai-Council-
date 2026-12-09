import { NextRequest } from "next/server";

export const dynamic = "force-dynamic";

export async function POST(request: NextRequest) {
  const base = (process.env.API_URL || process.env.NEXT_PUBLIC_API_URL || "https://ai-council-api-rqsy.onrender.com").replace(/\/+$/, "");
  try {
    const upstream = await fetch(`${base}/api/v1/council`, {
      method: "POST",
      headers: {
        "content-type": request.headers.get("content-type") || "application/json",
        "accept": request.headers.get("accept") || "text/event-stream",
      },
      body: await request.arrayBuffer(),
      cache: "no-store",
      signal: request.signal,
    });
    return new Response(upstream.body, {
      status: upstream.status,
      headers: {
        "content-type": upstream.headers.get("content-type") || "application/json",
        "cache-control": upstream.headers.get("cache-control") || "no-store",
        ...(upstream.headers.get("x-accel-buffering") ? { "x-accel-buffering": upstream.headers.get("x-accel-buffering") } : {}),
      },
    });
  } catch {
    return Response.json({ detail: "The AI Council API could not be reached from the web server." }, { status: 502 });
  }
}

export async function OPTIONS() {
  return new Response(null, { status: 204 });
}
