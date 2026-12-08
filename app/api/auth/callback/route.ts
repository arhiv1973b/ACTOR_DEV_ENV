export const dynamic = 'force-dynamic';
import { type NextRequest, NextResponse } from 'next/server';
import { cookies } from 'next/headers';

export async function GET(req: NextRequest) {
  const url = req.nextUrl;
  const code = url.searchParams.get('code');
  const state = url.searchParams.get('state');
  const error = url.searchParams.get('error');

  if (error) {
    return NextResponse.redirect(new URL(`/?error=${encodeURIComponent(error)}`, req.url));
  }

  const cookieStore = await cookies();
  const storedState = cookieStore.get('oauth_state')?.value;
  const codeVerifier = cookieStore.get('oauth_code_verifier')?.value;

  if (!code || !state || !storedState || state !== storedState || !codeVerifier) {
    return NextResponse.redirect(new URL('/?error=invalid_state_or_code', req.url));
  }

  // Exchange code for tokens
  const tokenParams = new URLSearchParams({
    client_id: process.env.NEXT_PUBLIC_VERCEL_APP_CLIENT_ID as string,
    client_secret: process.env.VERCEL_APP_CLIENT_SECRET as string,
    code,
    redirect_uri: `${url.origin}/api/auth/callback`,
    code_verifier: codeVerifier,
    grant_type: 'authorization_code',
  });

  const tokenRes = await fetch('https://api.vercel.com/oauth/access_token', {
    method: 'POST',
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    body: tokenParams.toString(),
  });

  if (!tokenRes.ok) {
    const errText = await tokenRes.text();
    console.error('Token exchange failed:', errText);
    return NextResponse.redirect(new URL('/?error=token_exchange_failed', req.url));
  }

  const tokenData = await tokenRes.json();
  const accessToken = tokenData.access_token;
  const refreshToken = tokenData.refresh_token;

  // Store access token in secure cookie
  cookieStore.set('vercel_access_token', accessToken, {
    maxAge: tokenData.expires_in || 7200,
    secure: true,
    httpOnly: true,
    sameSite: 'lax',
  });

  if (refreshToken) {
    cookieStore.set('vercel_refresh_token', refreshToken, {
      maxAge: 30 * 24 * 60 * 60, // 30 days
      secure: true,
      httpOnly: true,
      sameSite: 'lax',
    });
  }

  // Clean up transient verification cookies
  cookieStore.delete('oauth_state');
  cookieStore.delete('oauth_nonce');
  cookieStore.delete('oauth_code_verifier');

  return NextResponse.redirect(new URL('/profile', req.url));
}
