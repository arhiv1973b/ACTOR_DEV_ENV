import SignInWithVercel from './components/SignInWithVercel';
import { cookies } from 'next/headers';
import { redirect } from 'next/navigation';

export default async function HomePage() {
  const cookieStore = await cookies();
  const token = cookieStore.get('vercel_access_token')?.value;

  if (token) {
    redirect('/profile');
  }

  return (
    <main className="flex min-h-screen flex-col items-center justify-center p-24">
      <div className="z-10 max-w-5xl w-full items-center justify-center text-center flex flex-col gap-6">
        <h1 className="text-4xl font-extrabold tracking-tight">Sign in with Vercel</h1>
        <p className="text-zinc-600 dark:text-zinc-400 max-w-md">
          Authenticate securely using your Vercel account with PKCE S256 and OAuth 2.0.
        </p>
        <div className="pt-4 flex flex-col sm:flex-row gap-4 justify-center items-center flex-wrap">
          <SignInWithVercel />
          <a
            href="https://arhiv1973b.github.io/apostille-archive-english/"
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center justify-center rounded-md border border-zinc-300 px-4 py-2 text-sm font-medium text-zinc-700 hover:bg-zinc-100 transition-colors dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-800"
          >
            Apostille Archive (English)
          </a>
        </div>
        <div className="mt-6 p-4 border border-zinc-200 dark:border-zinc-800 rounded-lg max-w-2xl text-left text-xs bg-white dark:bg-zinc-900">
          <h2 className="font-bold text-sm mb-2 text-zinc-900 dark:text-zinc-100">Handshaked Analysis Nodes & Evidence Weights:</h2>
          <ul className="list-disc list-inside space-y-1 text-zinc-600 dark:text-zinc-400">
            <li>Case 3/2917/2026 Analysis (.json / .yaml)</li>
            <li>Prosecution Inaction & Medical Data Analysis (.json / .yaml)</li>
            <li>Macheret Evidence Weights Tokens (.json)</li>
            <li>Macheret AI Routing Tokens (.yaml)</li>
            <li>Jus Cogens Temporal Tokenization & Erga Omnes Vectors</li>
          </ul>
          <div className="mt-4 pt-2 border-t border-zinc-100 dark:border-zinc-800 flex justify-between items-center flex-wrap gap-2">
            <span className="text-zinc-500">Master Unified Telemetry Feed:</span>
            <a href="/api/telemetry" target="_blank" className="text-blue-600 dark:text-blue-400 hover:underline font-mono">/api/telemetry →</a>
          </div>
        </div>
        <footer className="mt-12 text-xs text-zinc-500 dark:text-zinc-500">
          © 2026 Maceret Forensic Archive & Actor Dev Env. All rights reserved. Protected under international copyright and Vienna Convention norms.
        </footer>
      </div>
    </main>
  );
}
