import { NavLink } from 'react-router-dom'
import './Layout.css'

interface LayoutProps {
  children: React.ReactNode
}

function Layout({ children }: LayoutProps) {
  return (
    <div className="layout">
      <aside className="sidebar">
        <div className="logo">
          <h2>TNC 2.0</h2>
        </div>
        <nav className="nav">
          <NavLink to="/" className={({ isActive }) => isActive ? 'active' : ''}>
            Dashboard
          </NavLink>
          <NavLink to="/bots" className={({ isActive }) => isActive ? 'active' : ''}>
            Bots
          </NavLink>
          <NavLink to="/documents" className={({ isActive }) => isActive ? 'active' : ''}>
            Documents
          </NavLink>
          <NavLink to="/chats" className={({ isActive }) => isActive ? 'active' : ''}>
            Chats
          </NavLink>
          <NavLink to="/analytics" className={({ isActive }) => isActive ? 'active' : ''}>
            Analytics
          </NavLink>
          <NavLink to="/settings" className={({ isActive }) => isActive ? 'active' : ''}>
            Settings
          </NavLink>
        </nav>
      </aside>
      <main className="main">
        <header className="header">
          <h1>Admin Panel</h1>
          <div className="user">
            <span>Admin</span>
          </div>
        </header>
        <div className="content">
          {children}
        </div>
      </main>
    </div>
  )
}

export default Layout
