import { NextRequest, NextResponse } from "next/server";

export async function GET(
  request: NextRequest,
  context: { params: Promise<{ short_code: string }> }
) {
  const { short_code } = await context.params;
  const backendBase = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/$/, "");
  const search = request.nextUrl.search || "";
  const target = `${backendBase}/${encodeURIComponent(short_code)}${search}`;
  return NextResponse.redirect(target, 307);
}
