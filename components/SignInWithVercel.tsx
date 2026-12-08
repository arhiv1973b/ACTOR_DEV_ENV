'use client';

export default function SignInWithVercel() {
  return (
    <a
      href="/api/auth/authorize"
      className="inline-flex items-center justify-center rounded-md bg-black px-4 py-2 text-sm font-medium text-white hover:bg-zinc-800 transition-colors"
    >
      Sign in with Vercel
    </a>
  );
}
