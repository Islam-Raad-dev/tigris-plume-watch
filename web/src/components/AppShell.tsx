import { useEffect, useRef, useState, type ReactNode } from 'react';
import { Link, NavLink, useLocation } from 'react-router-dom';
import { Icon, type IconName } from './Icon';

interface NavItem {
  readonly to: string;
  readonly label: string;
  readonly icon: IconName;
  readonly end?: boolean;
}

const NAV_ITEMS: readonly NavItem[] = [
  { to: '/', label: 'الرئيسية', icon: 'map', end: true },
  { to: '/evidence', label: 'الأدلة', icon: 'fact_check' },
  { to: '/replay', label: 'إعادة نيسان 2026', icon: 'history' },
  { to: '/eta', label: 'زمن الوصول', icon: 'schedule' },
  { to: '/about', label: 'عن المشروع', icon: 'info' },
];

interface AppShellProps {
  children: ReactNode;
  topBanner?: ReactNode;
}

function BrandLink() {
  return (
    <Link to="/" className="brand-link">
      <span className="brand-mark" aria-hidden="true">
        <Icon name="water_drop" size={18} />
      </span>
      <span>مرصد بقعة دجلة</span>
    </Link>
  );
}

function NavList({ onNavigate }: { onNavigate?: () => void }) {
  return (
    <ul className="nav-list">
      {NAV_ITEMS.map((item) => (
        <li key={item.to}>
          <NavLink
            to={item.to}
            end={item.end}
            onClick={onNavigate}
            className={({ isActive }) =>
              isActive ? 'nav-link nav-link--active' : 'nav-link'
            }
          >
            <Icon name={item.icon} size={18} />
            <span>{item.label}</span>
          </NavLink>
        </li>
      ))}
    </ul>
  );
}

export function AppShell({ children, topBanner }: AppShellProps) {
  const [isMenuOpen, setIsMenuOpen] = useState(false);
  const menuButtonRef = useRef<HTMLButtonElement>(null);
  const location = useLocation();

  useEffect(() => {
    setIsMenuOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    if (!isMenuOpen) {
      return;
    }

    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        setIsMenuOpen(false);
        menuButtonRef.current?.focus();
      }
    }

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isMenuOpen]);

  return (
    <>
      <a href="#main-content" className="skip-link">
        تخطّي إلى المحتوى الرئيسي
      </a>

      <div className="app-shell">
        <aside className="nav-rail" aria-label="شريط التنقل الجانبي">
          <div className="nav-rail__top">
            <div className="nav-rail__brand">
              <BrandLink />
            </div>
            <nav aria-label="التنقل الرئيسي">
              <NavList />
            </nav>
          </div>
        </aside>

        <div className="app-body">
          <header className="mobile-header">
            <div className="mobile-header-bar">
              <BrandLink />
              <button
                ref={menuButtonRef}
                type="button"
                id="mobile-menu-btn"
                className="mobile-menu-btn"
                aria-expanded={isMenuOpen}
                aria-controls="mobile-menu"
                aria-label={isMenuOpen ? 'إغلاق القائمة' : 'فتح القائمة'}
                onClick={() => setIsMenuOpen((open) => !open)}
              >
                <Icon name={isMenuOpen ? 'close' : 'menu'} size={20} />
                <span>القائمة</span>
              </button>
            </div>

            <nav
              id="mobile-menu"
              aria-label="قائمة التنقل"
              className="mobile-nav"
              hidden={!isMenuOpen}
            >
              <NavList onNavigate={() => setIsMenuOpen(false)} />
            </nav>
          </header>

          {topBanner}

          <main id="main-content" className="app-main" tabIndex={-1}>
            {children}
          </main>
        </div>
      </div>
    </>
  );
}
