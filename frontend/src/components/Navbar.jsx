import { useRole } from '../context/RoleContext.jsx'
import { FEATURES } from '../features/registry.js'
import { Link } from '../router.jsx'
import RoleSwitcher from './RoleSwitcher.jsx'

export default function Navbar({ activeKey }) {
  const { isLecturer } = useRole()
  const visibleFeatures = FEATURES.filter((f) => !f.lecturerOnly || isLecturer)

  return (
    <header className="navbar">
      <div className="navbar__inner">
        <div className="navbar__left">
          <Link to="/attendance" className="navbar__brand">
            <span className="navbar__logo" aria-hidden="true">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
                <path d="M22 10v6M2 10l10-5 10 5-10 5z" />
                <path d="M6 12v5c0 2 2 3 6 3s6-1 6-3v-5" />
              </svg>
            </span>
            <span className="navbar__brand-text">ClassPulse</span>
          </Link>

          <nav className="navbar__tabs" aria-label="Primary navigation">
            {visibleFeatures.map((feature) => {
              const isActive = activeKey === feature.key
              return (
                <Link
                  key={feature.key}
                  to={feature.path}
                  className={`navbar__tab ${isActive ? 'is-active' : ''}`}
                  aria-current={isActive ? 'page' : undefined}
                >
                  <span className="navbar__tab-icon" aria-hidden="true">{feature.icon}</span>
                  <span>{feature.label}</span>
                  {feature.lecturerOnly && (
                    <span className="badge badge--info badge--tiny">Pro</span>
                  )}
                </Link>
              )
            })}
          </nav>
        </div>

        <RoleSwitcher />
      </div>
    </header>
  )
}
