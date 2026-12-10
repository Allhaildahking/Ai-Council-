import { NextRequest } from "next/server";

export const dynamic = "force-dynamic";

export async function GET(request: NextRequest) {
  const base = (process.env.API_URL || process.env.NEXT_PUBLIC_API_URL || "https://ai-council-api-rqsy.onrender.com").replace(/\/+$/, "");
  try {
    const gatewaySecret = process.env.COUNCIL_GATEWAY_SECRET;\n    const upstream = await fetch(`${base}/api/v1/capabilities${request.nextUrl.search}`, { headers: gatewaySecret ? { "x-council-gateway-key": gatewaySecret } : {}, cache: "no-store", signal: request.signal });
    return new Response(upstream.body, {
      status: upstream.status,
      headers: { "content-type": upstream.headers.get("content-type") || "application/json", "cache-control": "no-store" },
    });
  } catch {
    return Response.json({ detail: "The AI Council API could not be reached from the web server." }, { status: 502 });
  }
}
