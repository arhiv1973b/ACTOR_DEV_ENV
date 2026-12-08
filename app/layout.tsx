import './globals.css';
import type { Metadata } from 'next';

export const metadata: Metadata = {
  title: 'Sign in with Vercel',
  description: 'Next.js App Router Sign in with Vercel integration',
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body className="antialiased bg-zinc-50 text-zinc-900 dark:bg-zinc-950 dark:text-zinc-50">
        {children}
      </body>
    </html>
  );
}
