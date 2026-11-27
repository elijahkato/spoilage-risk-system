import { NavLink, Outlet } from 'react-router-dom';
import { useAuth } from '../auth.jsx';

export function Logo({ light = false }) {
  return (
    <div className="flex items-center gap-2.5">
      <svg viewBox="0 0 32 32" className="h-8 w-8 shrink-0" aria-hidden="true">
        <rect width="32" height="32" rx="8" fill={light ? '#ffffff' : '#1f6b43'} />
        <path d="M9 20c0-6 5-11 14-11-1 9-6 14-11 14-1.2 0-2.2-.3-3-1Zm0 3 7-7" stroke={light ? '#1f6b43' : '#fff'} strokeWidth="2.2" fill="none" strokeLinecap="round" />
      </svg>
      <div className="leading-tight">
        <div className={`font-bold ${light ? 'text-white' : 'text-brand-900'}`}>Spoilage Risk</div>
        <div className={`text-xs ${light ? 'text-brand-100' : 'text-stone-500'}`}>Prediction System</div>
      </div>
    </div>
  );
}

const links = [
  { to: '/', label: 'Dashboard', icon: 'M3 12l9-8 9 8M5 10v10h5v-6h4v6h5V10' },
  { to: '/predict', label: 'New check', icon: 'M12 5v14M5 12h14' },
  { to: '/history', label: 'History', icon: 'M12 8v4l3 2M21 12a9 9 0 1 1-9-9 9 9 0 0 1 9 9Z' },
];

function Icon({ d }) {
  return (
    <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={d} />
    </svg>
  );
}

export default function Layout() {
  const { user, logout } = useAuth();
  const navClass = ({ isActive }) =>
    `flex items-center gap-2 rounded-lg px-3 py-2 text-sm font-medium transition ${
      isActive ? 'bg-brand-50 text-brand-700' : 'text-stone-600 hover:bg-stone-100'
    }`;

  return (
    <div className="min-h-screen pb-20 md:pb-0">
      <header className="sticky top-0 z-20 border-b border-stone-200 bg-white/90 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-3">
          <Logo />
          <nav className="hidden items-center gap-1 md:flex">
            {links.map((l) => (
              <NavLink key={l.to} to={l.to} end className={navClass}>
                <Icon d={l.icon} />
                {l.label}
              </NavLink>
            ))}
          </nav>
          <div className="flex items-center gap-3">
            <span className="hidden text-sm text-stone-600 sm:inline">{user?.name}</span>
            <button className="btn-ghost" onClick={logout}>
              Log out
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-4 py-6">
        <Outlet />
      </main>

      {/* Bottom tab bar on phones */}
      <nav className="fixed inset-x-0 bottom-0 z-20 grid grid-cols-3 border-t border-stone-200 bg-white md:hidden">
        {links.map((l) => (
          <NavLink
            key={l.to}
            to={l.to}
            end
            className={({ isActive }) =>
              `flex flex-col items-center gap-0.5 py-2.5 text-xs font-medium ${isActive ? 'text-brand-600' : 'text-stone-500'}`
            }
          >
            <Icon d={l.icon} />
            {l.label}
          </NavLink>
        ))}
      </nav>
    </div>
  );
}
