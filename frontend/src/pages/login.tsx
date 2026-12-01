import { useState, type FormEvent } from "react";
import { supabase } from "../lib/supabase";

export function LoginPage() {
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  async function onSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    setPending(true);
    setError(null);
    const { error } = await supabase.auth.signInWithPassword({
      email: String(form.get("email")),
      password: String(form.get("password")),
    });
    setPending(false);
    if (error) setError(error.message === "Invalid login credentials" ? "That email and password don't match." : error.message);
  }

  return (
    <main className="flex flex-1 items-center justify-center p-6">
      <div className="w-full max-w-sm">
        <h1 className="mb-1 text-2xl font-semibold text-brand-800">Support Mate</h1>
        <p className="mb-6 text-sm text-slate-600">Rostering and session notes for your care team.</p>
        <form onSubmit={onSubmit} className="card space-y-4">
          <div>
            <label htmlFor="email" className="label">Email</label>
            <input id="email" name="email" type="email" autoComplete="email" required className="input" />
          </div>
          <div>
            <label htmlFor="password" className="label">Password</label>
            <input id="password" name="password" type="password" autoComplete="current-password" required className="input" />
          </div>
          {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
          <button type="submit" disabled={pending} className="btn-primary w-full">
            {pending ? "Signing in…" : "Sign in"}
          </button>
        </form>
        {import.meta.env.DEV && (
          <div className="mt-6 rounded-md bg-brand-50 p-4 text-xs text-slate-700">
            <p className="mb-2 font-medium">Demo accounts (password: <code>password123</code>)</p>
            <p>coordinator@, therapist@, speech@, worker@, participant@, carer@, admin@ example.com</p>
          </div>
        )}
      </div>
    </main>
  );
}
