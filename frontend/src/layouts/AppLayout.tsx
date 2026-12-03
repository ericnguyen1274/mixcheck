import { NavLink, Outlet } from 'react-router-dom'
import { Icon, type IconName } from '../components/Icon'
import { useAuth } from '../hooks/auth-context'

const LINKS: [string, string, IconName][] = [
  ['/', 'Dashboard', 'dashboard'],
  ['/analyze', 'Analyze', 'upload'],
  ['/compare', 'Comparison', 'compare'],
  ['/history', 'History', 'history'],
  ['/settings', 'Settings', 'settings'],
]

export function Brand() {
  return (
    <div className="flex items-center gap-3 font-display text-xl font-bold">
      <span className="text-violet">
        <Icon name="logo" size={30} />
      </span>
      MixCheck
    </div>
  )
}

export function AppLayout() {
  const { user, logout } = useAuth()
  return (
    <div className="flex min-h-screen flex-col lg:flex-row">
      <a href="#main" className="sr-only focus:not-sr-only focus:p-3">
        Skip to content
      </a>
      <aside className="border-line bg-[#0c0d22]/85 max-lg:border-b lg:w-60 lg:shrink-0 lg:border-r">
        <div className="flex flex-col gap-4 p-4 lg:sticky lg:top-0 lg:h-screen">
          <div className="px-2 pt-2 lg:pb-4">
            <Brand />
          </div>
          <nav aria-label="Main" className="flex gap-1 overflow-x-auto lg:flex-col">
            {LINKS.map(([to, label, icon]) => (
              <NavLink
                key={to}
                to={to}
                end={to === '/'}
                className={({ isActive }) =>
                  `flex min-h-11 items-center gap-3 rounded-xl px-3 whitespace-nowrap ${
                    isActive
                      ? 'bg-linear-to-r from-[#3a2a8c] to-[#1c1b52] font-semibold text-white'
                      : 'text-[#c5c9ea] hover:bg-white/5'
                  }`
                }
              >
                <Icon name={icon} size={18} />
                {label}
              </NavLink>
            ))}
          </nav>
          <div className="mt-auto flex items-center justify-between gap-2 px-2 text-sm max-lg:hidden">
            <span className="truncate text-muted" title={user?.email}>
              {user?.display_name}
            </span>
            <button type="button" className="link cursor-pointer" onClick={logout}>
              Sign out
            </button>
          </div>
        </div>
      </aside>
      <main id="main" className="mx-auto flex w-full max-w-6xl min-w-0 flex-col gap-6 p-4 sm:p-8">
        <Outlet />
      </main>
    </div>
  )
}
