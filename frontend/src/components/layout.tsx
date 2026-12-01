import { Link, NavLink, Outlet } from "react-router";
import { useAuth, useMe } from "../auth";
import { ROLE_LABELS } from "../lib/types";

export function Layout() {
  const me = useMe();
  const { signOut } = useAuth();
  const nav = ({ isActive }: { isActive: boolean }) =>
    `text-sm hover:text-brand-700 ${isActive ? "font-medium text-brand-700" : "text-slate-700"}`;
  return (
    <>
      <header className="border-b border-slate-200 bg-white">
        <nav className="mx-auto flex max-w-6xl items-center gap-6 px-4 py-3">
          <Link to="/" className="font-semibold text-brand-800">
            Support Mate
          </Link>
          <NavLink to="/" end className={nav}>
            Home
          </NavLink>
          <NavLink to="/roster" className={nav}>
            Roster
          </NavLink>
          <div className="ml-auto flex items-center gap-3 text-sm">
            <span className="text-slate-600">
              {me.full_name} <span className="text-slate-400">· {ROLE_LABELS[me.role]}</span>
            </span>
            <button onClick={() => void signOut()} className="text-slate-600 underline-offset-2 hover:underline">
              Sign out
            </button>
          </div>
        </nav>
      </header>
      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-6">
        <Outlet />
      </main>
    </>
  );
}
