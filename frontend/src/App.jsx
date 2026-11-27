import React from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import DashboardLayout from './layouts/DashboardLayout';

import Login from './pages/Login';
import Dashboard from './pages/Dashboard';
import Users from './pages/Users';
import FacialRegistration from './pages/FacialRegistration';
import AttendanceScanner from './pages/AttendanceScanner';
import AttendanceHistory from './pages/AttendanceHistory';
import Settings from './pages/Settings';

// Route guard for protected administrator routes
function ProtectedRoute({ children }) {
  const { isAuthenticated, loading } = useAuth();

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50">
        <div className="w-8 h-8 border-3 border-blue-600 border-t-transparent rounded-full animate-spin" />
      </div>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }

  return children;
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          {/* Public login route */}
          <Route path="/login" element={<Login />} />

          {/* Scanner route is accessible directly for kiosk attendance */}
          <Route
            path="/scanner"
            element={
              <DashboardLayout>
                <AttendanceScanner />
              </DashboardLayout>
            }
          >
            <Route index element={<AttendanceScanner />} />
          </Route>

          {/* Protected administrator routes */}
          <Route
            path="/"
            element={
              <ProtectedRoute>
                <DashboardLayout />
              </ProtectedRoute>
            }
          >
            <Route index element={<Dashboard />} />
            <Route path="users" element={<Users />} />
            <Route path="facial-registration" element={<FacialRegistration />} />
            <Route path="attendance-history" element={<AttendanceHistory />} />
            <Route path="settings" element={<Settings />} />
          </Route>

          {/* Fallback */}
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
