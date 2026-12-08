import { cookies } from 'next/headers';
import { redirect } from 'next/navigation';
import SignOut from '../components/SignOut';

interface VercelUser {
  user: {
    id: string;
    username: string;
    email: string;
    name?: string;
    avatar?: string;
  };
}

async function getUser(): Promise<VercelUser['user'] | null> {
  const cookieStore = await cookies();
  const token = cookieStore.get('vercel_access_token')?.value;

  if (!token) return null;

  try {
    const res = await fetch('https://api.vercel.com/v2/user', {
      headers: {
        Authorization: `Bearer ${token}`,
      },
      cache: 'no-store',
    });

    if (!res.ok) return null;
    const data: VercelUser = await res.json();
    return data.user;
  } catch (e) {
    console.error('Failed to fetch user info:', e);
    return null;
  }
}

export default async function ProfilePage() {
  const user = await getUser();

  if (!user) {
    redirect('/');
  }

  return (
    <main className="flex min-h-screen flex-col items-center justify-center p-24">
      <div className="z-10 max-w-5xl w-full items-center justify-between font-mono text-sm lg:flex flex-col gap-6">
        <h1 className="text-3xl font-bold">Vercel User Profile</h1>
        <div className="p-6 border rounded-lg shadow-sm bg-white dark:bg-zinc-900 flex flex-col gap-4 w-full max-w-md">
          {user.avatar && (
            <img
              src={user.avatar}
              alt={user.username}
              className="w-20 h-20 rounded-full mx-auto"
            />
          )}
          <div className="space-y-2 text-center">
            <p className="text-lg font-semibold">{user.name || user.username}</p>
            <p className="text-zinc-500 text-sm">@{user.username}</p>
            <p className="text-zinc-600 text-sm">{user.email}</p>
          </div>
          <div className="pt-4 flex justify-center">
            <SignOut />
          </div>
        </div>
      </div>
    </main>
  );
}
