import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import api from '../services/api';
import { useOptionalAuth } from '../context/AuthContext';
import {
  Users,
  UserCheck,
  UserX,
  TrendingUp,
  Camera,
  UserPlus,
  Clock,
  Calendar,
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  Scan,
  Building2,
} from 'lucide-react';

export default function Dashboard() {
  const auth = useOptionalAuth();
  const admin = auth?.admin || null;
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const navigate = useNavigate();

  const fetchDashboardData = async () => {
    try {
      setLoading(true);
      setError('');
      const res = await api.get('/dashboard/overview');
      setData(res.data);
    } catch (err) {
      console.error('Failed to load dashboard:', err);
      setError('Could not load dashboard statistics. Please ensure the backend is running.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchDashboardData();
  }, []);

  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[400px]">
        <div className="w-8 h-8 border-3 border-blue-600 border-t-transparent rounded-full animate-spin mb-3" />
        <p className="text-sm text-slate-500 font-medium">Loading attendance metrics from database...</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="p-6 bg-rose-50 border border-rose-200 rounded-2xl flex items-start gap-4 text-rose-700">
        <AlertCircle className="w-6 h-6 flex-shrink-0 mt-0.5" />
        <div>
          <h3 className="font-semibold text-base">Dashboard Error</h3>
          <p className="text-sm mt-1">{error}</p>
          <button
            onClick={fetchDashboardData}
            className="mt-3 px-3.5 py-1.5 bg-rose-600 text-white rounded-lg text-xs font-semibold hover:bg-rose-700 transition-colors"
          >
            Retry Loading
          </button>
        </div>
      </div>
    );
  }

  const { stats, trend, recent_attendance } = data || {};

  return (
    <div className="space-y-8">
      {/* Welcome Banner */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 pb-2 border-b border-slate-200/60">
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="text-2xl font-bold text-slate-900 tracking-tight">System Overview</h1>
            {admin?.username && (
              <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-blue-50 text-blue-700 border border-blue-200/70">
                <Building2 className="w-3.5 h-3.5" />
                <span>{admin.organization_name ? `${admin.organization_name} (${admin.username})` : `Workspace: ${admin.username}`}</span>
              </span>
            )}
          </div>
          <p className="text-sm text-slate-500 mt-0.5 flex items-center gap-2">
            <Calendar className="w-4 h-4 text-slate-400" />
            <span>Attendance Date: <strong className="text-slate-700">{stats?.current_date}</strong></span>
            <span className="text-slate-300">•</span>
            <Clock className="w-4 h-4 text-slate-400" />
            <span>Timezone: <strong className="text-slate-700">{stats?.timezone}</strong></span>
          </p>
        </div>

        <div className="flex items-center gap-3">
          <button
            onClick={() => navigate('/users')}
            className="inline-flex items-center gap-2 px-3.5 py-2 bg-white border border-slate-200 text-slate-700 rounded-lg text-sm font-medium hover:bg-slate-50 transition-colors shadow-2xs"
          >
            <UserPlus className="w-4 h-4 text-slate-500" />
            <span>Add User</span>
          </button>
          <button
            onClick={() => navigate('/scanner')}
            className="inline-flex items-center gap-2 px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-semibold hover:bg-blue-700 transition-all shadow-sm"
          >
            <Camera className="w-4 h-4" />
            <span>Open Scanner</span>
          </button>
        </div>
      </div>

      {/* KPI Stats Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
        {/* Total Registered Users */}
        <div className="bg-white p-5 rounded-xl border border-slate-200/80 shadow-2xs flex items-center justify-between">
          <div>
            <p className="text-xs font-semibold text-slate-500 uppercase tracking-wider">Total Registered</p>
            <p className="text-2xl font-bold text-slate-900 mt-1">{stats?.total_users ?? 0}</p>
            <p className="text-xs text-slate-400 mt-1">
              <strong className="text-emerald-600 font-semibold">{stats?.registered_faces ?? 0}</strong> with face profiles
            </p>
          </div>
          <div className="w-11 h-11 rounded-xl bg-blue-50 text-blue-600 flex items-center justify-center">
            <Users className="w-5 h-5" />
          </div>
        </div>

        {/* Present Today */}
        <div className="bg-white p-5 rounded-xl border border-slate-200/80 shadow-2xs flex items-center justify-between">
          <div>
            <p className="text-xs font-semibold text-slate-500 uppercase tracking-wider">Present Today</p>
            <p className="text-2xl font-bold text-emerald-600 mt-1">{stats?.present_today ?? 0}</p>
            <p className="text-xs text-slate-500 mt-1 flex flex-wrap items-center gap-1">
              <span className="text-emerald-600 font-semibold">{stats?.on_time_today ?? 0} Tepat</span> &bull;{' '}
              <span className="text-amber-600 font-semibold">{stats?.tolerated_today ?? 0} Dispensasi</span> &bull;{' '}
              <span className="text-rose-600 font-semibold">{stats?.late_today ?? 0} Telat</span>
            </p>
          </div>
          <div className="w-11 h-11 rounded-xl bg-emerald-50 text-emerald-600 flex items-center justify-center">
            <UserCheck className="w-5 h-5" />
          </div>
        </div>

        {/* Absent Today */}
        <div className="bg-white p-5 rounded-xl border border-slate-200/80 shadow-2xs flex items-center justify-between">
          <div>
            <p className="text-xs font-semibold text-slate-500 uppercase tracking-wider">Absent Today</p>
            <p className="text-2xl font-bold text-amber-600 mt-1">{stats?.absent_today ?? 0}</p>
            <p className="text-xs text-slate-400 mt-1">Active users not logged yet</p>
          </div>
          <div className="w-11 h-11 rounded-xl bg-amber-50 text-amber-600 flex items-center justify-center">
            <UserX className="w-5 h-5" />
          </div>
        </div>

        {/* Attendance Rate */}
        <div className="bg-white p-5 rounded-xl border border-slate-200/80 shadow-2xs flex items-center justify-between">
          <div>
            <p className="text-xs font-semibold text-slate-500 uppercase tracking-wider">Attendance Rate</p>
            <p className="text-2xl font-bold text-blue-600 mt-1">{stats?.attendance_rate ?? 0}%</p>
            <p className="text-xs text-slate-400 mt-1">Relative to active users</p>
          </div>
          <div className="w-11 h-11 rounded-xl bg-indigo-50 text-indigo-600 flex items-center justify-center">
            <TrendingUp className="w-5 h-5" />
          </div>
        </div>
      </div>

      {/* 7-Day Trend Chart & Quick Activity */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Trend Bar Visualization */}
        <div className="lg:col-span-2 bg-white p-6 rounded-xl border border-slate-200/80 shadow-2xs">
          <div className="flex items-center justify-between mb-6">
            <div>
              <h3 className="text-base font-bold text-slate-900">7-Day Attendance Trend</h3>
              <p className="text-xs text-slate-500">Daily verification volume across all sessions</p>
            </div>
            <span className="text-xs px-2.5 py-1 bg-slate-100 text-slate-600 rounded-md font-medium">
              Last 7 Days
            </span>
          </div>

          <div className="space-y-4">
            {trend && trend.length > 0 ? (
              trend.map((day, idx) => {
                const percent = day.total_users > 0 ? Math.min(100, Math.round((day.present_count / day.total_users) * 100)) : 0;
                return (
                  <div key={idx} className="space-y-1.5">
                    <div className="flex items-center justify-between text-xs font-medium">
                      <span className="text-slate-700 w-24">{day.date}</span>
                      <div className="flex items-center gap-2">
                        <span className="text-slate-900 font-semibold">{day.present_count} present</span>
                        <span className="text-slate-400">({percent}%)</span>
                      </div>
                    </div>
                    <div className="w-full bg-slate-100 rounded-full h-2.5 overflow-hidden">
                      <div
                        className="bg-blue-600 h-2.5 rounded-full transition-all duration-500"
                        style={{ width: `${percent}%` }}
                      />
                    </div>
                  </div>
                );
              })
            ) : (
              <p className="text-sm text-slate-400 text-center py-6">No historical records available yet.</p>
            )}
          </div>
        </div>

        {/* Quick Kiosk Launcher */}
        <div className="bg-gradient-to-br from-slate-900 to-slate-800 text-white p-6 rounded-xl shadow-sm flex flex-col justify-between">
          <div>
            <div className="w-10 h-10 rounded-lg bg-blue-500/20 text-blue-400 flex items-center justify-center mb-4">
              <Scan className="w-5 h-5" />
            </div>
            <h3 className="text-lg font-bold">Face Recognition Kiosk</h3>
            <p className="text-sm text-slate-300 mt-2 leading-relaxed">
              Launch the live attendance scanner in kiosk mode. Users position their face in front of the camera for automated identity matching and attendance recording.
            </p>
          </div>

          <div className="mt-6 pt-6 border-t border-slate-700/60">
            <button
              onClick={() => navigate('/scanner')}
              className="w-full py-2.5 px-4 bg-blue-600 hover:bg-blue-500 text-white rounded-lg text-sm font-semibold transition-colors flex items-center justify-center gap-2 cursor-pointer"
            >
              <Camera className="w-4 h-4" />
              <span>Launch Live Kiosk</span>
            </button>
          </div>
        </div>
      </div>

      {/* Recent Attendance Records Table */}
      <div className="bg-white rounded-xl border border-slate-200/80 shadow-2xs overflow-hidden">
        <div className="p-6 border-b border-slate-100 flex items-center justify-between">
          <div>
            <h3 className="text-base font-bold text-slate-900">Recent Attendance Logs</h3>
            <p className="text-xs text-slate-500">Latest successful verifications logged into MySQL</p>
          </div>
          <button
            onClick={() => navigate('/attendance-history')}
            className="text-xs font-semibold text-blue-600 hover:text-blue-700 transition-colors"
          >
            View Full History →
          </button>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm text-slate-600">
            <thead className="bg-slate-50 text-xs text-slate-500 uppercase tracking-wider border-b border-slate-100">
              <tr>
                <th className="px-6 py-3 font-semibold">User</th>
                <th className="px-6 py-3 font-semibold">ID Number</th>
                <th className="px-6 py-3 font-semibold">Department</th>
                <th className="px-6 py-3 font-semibold">Check-In Time</th>
                <th className="px-6 py-3 font-semibold">Verification Method</th>
                <th className="px-6 py-3 font-semibold">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {recent_attendance && recent_attendance.length > 0 ? (
                recent_attendance.map((record) => (
                  <tr key={record.id} className="hover:bg-slate-50/60 transition-colors">
                    <td className="px-6 py-3.5 font-semibold text-slate-900 flex items-center gap-2.5">
                      <div className="w-7 h-7 rounded-full bg-slate-100 border border-slate-200 flex items-center justify-center text-xs text-slate-700 font-bold">
                        {record.user_name.charAt(0)}
                      </div>
                      <span>{record.user_name}</span>
                    </td>
                    <td className="px-6 py-3.5 font-mono text-xs">{record.identity_number}</td>
                    <td className="px-6 py-3.5 text-xs text-slate-500">{record.department || '—'}</td>
                    <td className="px-6 py-3.5 font-mono text-xs text-slate-700">
                      {new Date(record.check_in_at).toLocaleTimeString()}
                    </td>
                    <td className="px-6 py-3.5">
                      <span className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-medium ${
                        record.verification_method === 'FACE_RECOGNITION'
                          ? 'bg-blue-50 text-blue-700 border border-blue-200/50'
                          : 'bg-purple-50 text-purple-700 border border-purple-200/50'
                      }`}>
                        {record.verification_method === 'FACE_RECOGNITION' ? 'Face Match' : 'Manual Override'}
                      </span>
                    </td>
                    <td className="px-6 py-3.5">
                      {record.status === 'LATE' ? (
                        <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-rose-50 text-rose-700 border border-rose-200">
                          <AlertTriangle className="w-3.5 h-3.5 text-rose-600" />
                          <span>Late</span>
                        </span>
                      ) : record.status === 'TOLERATED' ? (
                        <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-amber-50 text-amber-700 border border-amber-200">
                          <Clock className="w-3.5 h-3.5 text-amber-600" />
                          <span>Dispensasi</span>
                        </span>
                      ) : record.status === 'ON_TIME' ? (
                        <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
                          <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
                          <span>On Time</span>
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-blue-50 text-blue-700 border border-blue-200">
                          <CheckCircle2 className="w-3.5 h-3.5 text-blue-600" />
                          <span>{record.status}</span>
                        </span>
                      )}
                    </td>
                  </tr>
                ))
              ) : (
                <tr>
                  <td colSpan={6} className="px-6 py-8 text-center text-slate-400 text-sm">
                    No attendance records captured today yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
