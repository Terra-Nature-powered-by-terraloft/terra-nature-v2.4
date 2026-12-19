/**
 * Health Check Proxy
 * Next.js wrapper for Kappa health endpoint
 */

import { NextRequest, NextResponse } from "next/server";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function GET(request: NextRequest) {
  if (process.env.NODE_ENV !== 'development' || process.env.NEXT_PUBLIC_KAPPA_ENABLED === 'false') {
    return NextResponse.json({ error: 'Kappa is disabled' }, { status: 404 });
  }
  try {
    const kappaUrl = process.env.KAPPA_INTERNAL_URL || 'http://localhost:8000';
    const response = await fetch(`${kappaUrl}/api/kappa/health`, {
      method: "GET",
      signal: AbortSignal.timeout(5000),
      headers: {
        "Content-Type": "application/json",
      },
    });

    if (!response.ok) {
      return NextResponse.json(
        { error: "Kappa health check failed", status: response.status },
        { status: response.status }
      );
    }

    const data = await response.json();
    return NextResponse.json(data, {
      status: 200,
      headers: {
        "Cache-Control": "no-store",
        "Content-Type": "application/json",
      },
    });
  } catch (error) {
    console.error("[Kappa Health] Error:", error);
    return NextResponse.json(
      {
        error: "Kappa backend unreachable",
        timestamp: new Date().toISOString(),
      },
      { status: 503 }
    );
  }
}
