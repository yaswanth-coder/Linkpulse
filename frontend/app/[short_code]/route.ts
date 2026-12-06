import { NextRequest, NextResponse } from "next/server";

export async function GET(
  request: NextRequest,
  context: { params: Promise<{ short_code: string }> }
) {
  const { short_code } = await context.params;
  const backendBase = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/$/, "");
  const params = new URLSearchParams(request.nextUrl.searchParams);
  params.delete("password");
  const qs = params.toString();
  const target = `${backendBase}/${encodeURIComponent(short_code)}${qs ? `?${qs}` : ""}`;
  return NextResponse.redirect(target, 307);
}
