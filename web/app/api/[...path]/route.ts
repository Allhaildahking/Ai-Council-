import { NextRequest } from "next/server";

export const dynamic = "force-dynamic";

const API_BASE = (
  process.env.API_URL ||
  process.env.NEXT_PUBLIC_API_URL ||
  "https://ai-council-api-rqsy.onrender.com"
).replace(/\/+$/, "");

async function proxy(request: NextRequest, context: { params: Promise<{ path: string[] }> }) {
  const { path } = await context.params;
  const target = `${API_BASE}/${path.map(encodeURIComponent).join("/")}${request.nextUrl.search}`;

  try {
    const upstream = await fetch(target, {
      method: request.method,
      headers: {
        ...(request.headers.get("content-type")
          ? { "content-type": request.headers.get("content-type") as string }
          : {}),
        ...(request.headers.get("accept")
          ? { accept: request.headers.get("accept") as string }
          : {}),
        ...(process.env.COUNCIL_GATEWAY_SECRET
          ? { "x-council-gateway-key": process.env.COUNCIL_GATEWAY_SECRET }
          : {}),
      },
      body: request.method === "GET" || request.method === "HEAD"
        ? undefined
        : await request.arrayBuffer(),
      cache: "no-store",
      signal: request.signal,
    });

    return new Response(upstream.body, {
      status: upstream.status,
      headers: {
        "content-type": upstream.headers.get("content-type") || "application/json",
        "cache-control": upstream.headers.get("cache-control") || "no-store",
        ...(upstream.headers.get("x-accel-buffering")
          ? { "x-accel-buffering": upstream.headers.get("x-accel-buffering") as string }
          : {}),
      },
    });
  } catch {
    return Response.json(
      { detail: "The AI Council API could not be reached from the web server." },
      { status: 502 },
    );
  }
}

export async function GET(request: NextRequest, context: { params: Promise<{ path: string[] }> }) {
  return proxy(request, context);
}

export async function POST(request: NextRequest, context: { params: Promise<{ path: string[] }> }) {
  return proxy(request, context);
}

export async function OPTIONS() {
  return new Response(null, { status: 204 });
}
