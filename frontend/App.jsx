import React, { useState, useEffect } from 'react';
import SplashIntro from './components/SplashIntro';
import DashboardLayout from './layouts/DashboardLayout';
import LoginPage from './pages/LoginPage';
import DashboardPage from './pages/DashboardPage';
import WorkbenchPage from './pages/WorkbenchPage';
import DocumentPage from './pages/DocumentPage';
import MultimodalPage from './pages/MultimodalPage';
import AgentPage from './pages/AgentPage';
import SandboxPage from './pages/SandboxPage';
import ReportPage from './pages/ReportPage';
import AuditPage from './pages/AuditPage';
import UserManagementPage from './pages/UserManagementPage';
import SettingsPage from './pages/SettingsPage';
import { api } from './services/api';

export default function App() {
  const [showIntro, setShowIntro] = useState(() => {
    return !sessionStorage.getItem('sentinelmind_intro_shown');
  });
  const [currentUser, setCurrentUser] = useState(null);
  const [activePage, setActivePage] = useState('dashboard');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    // Check existing session
    const savedUser = api.getCurrentUser();
    const token = localStorage.getItem('sentinelmind_token');
    if (token && savedUser) {
      setCurrentUser(savedUser);
    }
    setLoading(false);
  }, []);

  const handleLoginSuccess = (user) => {
    setCurrentUser(user);
    setActivePage('dashboard');
  };

  const handleLogout = () => {
    api.logout();
    setCurrentUser(null);
  };

  const handleIntroComplete = () => {
    sessionStorage.setItem('sentinelmind_intro_shown', 'true');
    setShowIntro(false);
  };

  const handleSwitchRole = async (targetRole) => {
    const creds = {
      admin: { u: 'admin', p: 'admin123' },
      engineer: { u: 'engineer', p: 'engineer123' },
      viewer: { u: 'viewer', p: 'viewer123' }
    };
    const c = creds[targetRole];
    if (c) {
      try {
        const res = await api.login(c.u, c.p);
        setCurrentUser(res.user);
      } catch (err) {
        console.error('Role switch failed:', err);
      }
    }
  };

  if (showIntro) {
    return <SplashIntro onComplete={handleIntroComplete} />;
  }

  if (loading) {
    return (
      <div style={{
        height: '100vh',
        backgroundColor: 'var(--bg-primary)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        color: 'var(--text-main)',
        fontSize: '0.9rem',
        fontWeight: 600
      }}>
        <div style={{ textAlign: 'center' }}>
          <div className="status-pulse" style={{ width: '12px', height: '12px', margin: '0 auto 12px' }} />
          <div>Initializing SentinelMind Sovereign Environment...</div>
        </div>
      </div>
    );
  }

  // If unauthenticated: render Login Page
  if (!currentUser) {
    return <LoginPage onLoginSuccess={handleLoginSuccess} />;
  }

  // Subsystem component routing
  const renderPage = () => {
    switch (activePage) {
      case 'dashboard':
        return <DashboardPage setActivePage={setActivePage} />;
      case 'workbench':
        return <WorkbenchPage />;
      case 'documents':
        return <DocumentPage currentUser={currentUser} />;
      case 'multimodal':
        return <MultimodalPage />;
      case 'agents':
        return <AgentPage currentUser={currentUser} />;
      case 'sandbox':
        return <SandboxPage currentUser={currentUser} />;
      case 'reports':
        return <ReportPage currentUser={currentUser} />;
      case 'audit':
        return <AuditPage currentUser={currentUser} />;
      case 'users':
        return <UserManagementPage currentUser={currentUser} />;
      case 'settings':
        return <SettingsPage currentUser={currentUser} />;
      default:
        return <DashboardPage setActivePage={setActivePage} />;
    }
  };

  return (
    <DashboardLayout
      activePage={renderPage()}
      setActivePage={setActivePage}
      currentUser={currentUser}
      onLogout={handleLogout}
      onSwitchRole={handleSwitchRole}
    />
  );
}
