import React, { createContext, useContext, useState, useEffect } from 'react';
import api from '../services/api';

const AuthContext = createContext(null);

export const AuthProvider = ({ children }) => {
  const [admin, setAdmin] = useState(null);
  const [token, setToken] = useState(() => {
    try {
      return typeof window !== 'undefined' && window.localStorage
        ? window.localStorage.getItem('faceattend_token')
        : null;
    } catch {
      return null;
    }
  });
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchCurrentAdmin = async () => {
      if (!token) {
        setLoading(false);
        return;
      }
      try {
        const res = await api.get('/auth/me');
        setAdmin(res.data);
      } catch (err) {
        console.error('Failed to authenticate token:', err);
        logout();
      } finally {
        setLoading(false);
      }
    };

    fetchCurrentAdmin();
  }, [token]);

  const login = async (username, password) => {
    const res = await api.post('/auth/login', { username, password });
    const newToken = res.data.access_token;
    localStorage.setItem('faceattend_token', newToken);
    setToken(newToken);

    // Fetch admin info
    const meRes = await api.get('/auth/me', {
      headers: { Authorization: `Bearer ${newToken}` },
    });
    setAdmin(meRes.data);
    localStorage.setItem('faceattend_admin', JSON.stringify(meRes.data));
    return meRes.data;
  };

  const register = async (username, password, organizationName = '') => {
    const payload = {
      username: username.trim(),
      password,
      organization_name: organizationName.trim() || null,
    };
    const res = await api.post('/auth/register', payload);
    const newToken = res.data.access_token;
    localStorage.setItem('faceattend_token', newToken);
    setToken(newToken);

    const adminData =
      res.data.admin ||
      (
        await api.get('/auth/me', {
          headers: { Authorization: `Bearer ${newToken}` },
        })
      ).data;
    setAdmin(adminData);
    localStorage.setItem('faceattend_admin', JSON.stringify(adminData));
    return adminData;
  };

  const logout = () => {
    localStorage.removeItem('faceattend_token');
    localStorage.removeItem('faceattend_admin');
    setToken(null);
    setAdmin(null);
  };

  return (
    <AuthContext.Provider
      value={{
        admin,
        token,
        isAuthenticated: !!token,
        loading,
        login,
        register,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};

export const useOptionalAuth = () => {
  return useContext(AuthContext);
};
