export const dynamic = 'force-dynamic';
import { type NextRequest, NextResponse } from 'next/server';
import { cookies } from 'next/headers';

export async function POST(req: NextRequest) {
  const cookieStore = await cookies();
  const accessToken = cookieStore.get('vercel_access_token')?.value;

  if (accessToken) {
    try {
      await fetch('https://api.vercel.com/oauth/invalidate', {
        method: 'POST',
        headers: {
          Authorization: `Bearer ${accessToken}`,
          'Content-Type': 'application/json',
        },
      });
    } catch (e) {
      console.error('Token revocation error:', e);
    }
  }

  cookieStore.delete('vercel_access_token');
  cookieStore.delete('vercel_refresh_token');

  return NextResponse.json({ success: true });
}
