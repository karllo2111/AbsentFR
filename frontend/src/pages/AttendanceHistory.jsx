import React, { useState, useEffect } from 'react';
import api from '../services/api';
import {
  History,
  Download,
  Search,
  Calendar,
  Filter,
  CheckCircle2,
  AlertTriangle,
  Clock,
  ChevronLeft,
  ChevronRight,
  ShieldCheck,
  Camera,
  FileSpreadsheet,
} from 'lucide-react';

export default function AttendanceHistory() {
  const [records, setRecords] = useState([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [limit] = useState(15);
  const [search, setSearch] = useState('');
  const [attendanceDate, setAttendanceDate] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [methodFilter, setMethodFilter] = useState('');
  const [sessionCode, setSessionCode] = useState('');
  const [loading, setLoading] = useState(true);
  const [exporting, setExporting] = useState(false);

  const fetchRecords = async () => {
    try {
      setLoading(true);
      const params = { page, limit };
      if (search.trim()) params.search = search.trim();
      if (attendanceDate) params.attendance_date = attendanceDate;
      if (statusFilter) params.status = statusFilter;
      if (methodFilter) params.verification_method = methodFilter;
      if (sessionCode) params.session_code = sessionCode;

      const res = await api.get('/attendance', { params });
      setRecords(res.data.items);
      setTotal(res.data.total);
    } catch (err) {
      console.error('Failed to load attendance records:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchRecords();
  }, [page, attendanceDate, statusFilter, methodFilter, sessionCode]);

  const handleSearchSubmit = (e) => {
    e.preventDefault();
    setPage(1);
    fetchRecords();
  };

  const handleExportCSV = async () => {
    try {
      setExporting(true);
      const params = {};
      if (search.trim()) params.search = search.trim();
      if (attendanceDate) params.attendance_date = attendanceDate;
      if (statusFilter) params.status = statusFilter;
      if (methodFilter) params.verification_method = methodFilter;
      if (sessionCode) params.session_code = sessionCode;

      const res = await api.get('/attendance/export', {
        params,
        responseType: 'blob',
      });

      // Trigger browser download
      const blob = new Blob([res.data], { type: 'text/csv;charset=utf-8;' });
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `FaceAttend_Report_${new Date().toISOString().slice(0, 10)}.csv`);
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      window.URL.revokeObjectURL(url);
    } catch (err) {
      console.error('Export failed:', err);
      alert('Failed to export CSV report.');
    } finally {
      setExporting(false);
    }
  };

  const totalPages = Math.ceil(total / limit) || 1;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 pb-2 border-b border-slate-200/60">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 tracking-tight">Attendance Records</h1>
          <p className="text-sm text-slate-500">
            Audit log of biometric face recognitions and administrative overrides
          </p>
        </div>

        <button
          onClick={handleExportCSV}
          disabled={exporting}
          className="inline-flex items-center gap-2 px-4 py-2 bg-emerald-600 text-white rounded-lg text-sm font-semibold hover:bg-emerald-700 disabled:opacity-50 transition-all shadow-sm cursor-pointer"
        >
          {exporting ? (
            <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" />
          ) : (
            <Download className="w-4 h-4" />
          )}
          <span>Export to CSV</span>
        </button>
      </div>

      {/* Filter Toolbar */}
      <div className="bg-white p-4 rounded-xl border border-slate-200/80 shadow-2xs space-y-3">
        <form onSubmit={handleSearchSubmit} className="flex flex-col md:flex-row gap-3">
          <div className="relative flex-1">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search by user name or ID number..."
              className="w-full pl-9 pr-3 py-2 border border-slate-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>
          <button
            type="submit"
            className="px-4 py-2 bg-slate-800 hover:bg-slate-700 text-white text-xs font-semibold rounded-lg transition-colors"
          >
            Filter
          </button>
        </form>

        <div className="flex flex-wrap items-center gap-3 pt-2 border-t border-slate-100 text-xs">
          <div className="flex items-center gap-1.5">
            <Calendar className="w-4 h-4 text-slate-400" />
            <input
              type="date"
              value={attendanceDate}
              onChange={(e) => {
                setAttendanceDate(e.target.value);
                setPage(1);
              }}
              className="px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white text-slate-700 text-xs focus:ring-1 focus:ring-blue-500"
            />
            {attendanceDate && (
              <button
                onClick={() => setAttendanceDate('')}
                className="text-slate-400 hover:text-slate-600 underline"
              >
                Clear
              </button>
            )}
          </div>

          <select
            value={methodFilter}
            onChange={(e) => {
              setMethodFilter(e.target.value);
              setPage(1);
            }}
            className="px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white text-slate-700 text-xs"
          >
            <option value="">All Verification Methods</option>
            <option value="FACE_RECOGNITION">Face Recognition</option>
            <option value="MANUAL_OVERRIDE">Manual Override</option>
          </select>

          <select
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value);
              setPage(1);
            }}
            className="px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white text-slate-700 text-xs"
          >
            <option value="">All Statuses</option>
            <option value="ON_TIME">On Time (Tepat Waktu)</option>
            <option value="TOLERATED">Dispensasi (Within Tolerance)</option>
            <option value="LATE">Late (Terlambat)</option>
            <option value="PRESENT">Present (General)</option>
          </select>

          <select
            value={sessionCode}
            onChange={(e) => {
              setSessionCode(e.target.value);
              setPage(1);
            }}
            className="px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white text-slate-700 text-xs"
          >
            <option value="">All Sessions</option>
            <option value="REGULAR">REGULAR</option>
            <option value="MORNING">MORNING</option>
            <option value="AFTERNOON">AFTERNOON</option>
          </select>
        </div>
      </div>

      {/* Table */}
      <div className="bg-white rounded-xl border border-slate-200/80 shadow-2xs overflow-hidden">
        {loading ? (
          <div className="p-12 text-center">
            <div className="w-8 h-8 border-3 border-blue-600 border-t-transparent rounded-full animate-spin mx-auto mb-2" />
            <p className="text-sm text-slate-500">Querying MySQL attendance records...</p>
          </div>
        ) : records.length === 0 ? (
          <div className="p-12 text-center text-slate-400">
            <History className="w-12 h-12 mx-auto mb-3 opacity-30" />
            <p className="text-base font-semibold text-slate-700">No attendance records found</p>
            <p className="text-xs text-slate-500 mt-1">Adjust filters or record a new attendance event.</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm text-slate-600">
              <thead className="bg-slate-50 text-xs text-slate-500 uppercase tracking-wider border-b border-slate-100">
                <tr>
                  <th className="px-6 py-3.5 font-semibold whitespace-nowrap">User</th>
                  <th className="px-6 py-3.5 font-semibold whitespace-nowrap">Identity ID</th>
                  <th className="px-6 py-3.5 font-semibold whitespace-nowrap">Date</th>
                  <th className="px-6 py-3.5 font-semibold whitespace-nowrap">Type</th>
                  <th className="px-6 py-3.5 font-semibold whitespace-nowrap">Time</th>
                  <th className="px-6 py-3.5 font-semibold whitespace-nowrap">Session</th>
                  <th className="px-6 py-3.5 font-semibold whitespace-nowrap">Method</th>
                  <th className="px-6 py-3.5 font-semibold whitespace-nowrap">Match Metric</th>
                  <th className="px-6 py-3.5 font-semibold whitespace-nowrap">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {records.map((r) => (
                  <tr key={r.id} className="hover:bg-slate-50/60 transition-colors">
                    <td className="px-6 py-3.5 font-semibold text-slate-900 whitespace-nowrap">
                      {r.user_name}
                      {r.department && <span className="block text-xs font-normal text-slate-400">{r.department}</span>}
                    </td>
                    <td className="px-6 py-3.5 font-mono text-xs text-slate-700 whitespace-nowrap">{r.identity_number}</td>
                    <td className="px-6 py-3.5 text-xs text-slate-600 whitespace-nowrap">{r.attendance_date}</td>
                    <td className="px-6 py-3.5 whitespace-nowrap">
                      <span className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-bold whitespace-nowrap ${
                        r.attendance_type === 'CHECK_OUT'
                          ? 'bg-purple-100 text-purple-800'
                          : 'bg-blue-100 text-blue-800'
                      }`}>
                        {r.attendance_type === 'CHECK_OUT' ? 'Check-Out' : 'Check-In'}
                      </span>
                    </td>
                    <td className="px-6 py-3.5 font-mono text-xs font-semibold text-slate-800 whitespace-nowrap">
                      {new Date(r.attendance_type === 'CHECK_OUT' && r.check_out_at ? r.check_out_at : r.check_in_at).toLocaleTimeString()}
                    </td>
                    <td className="px-6 py-3.5 font-mono text-xs text-slate-600 whitespace-nowrap">{r.session_code}</td>
                    <td className="px-6 py-3.5 whitespace-nowrap">
                      <span className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-medium whitespace-nowrap ${
                        r.verification_method === 'FACE_RECOGNITION'
                          ? 'bg-blue-50 text-blue-700 border border-blue-200/50'
                          : 'bg-purple-50 text-purple-700 border border-purple-200/50'
                      }`}>
                        {r.verification_method === 'FACE_RECOGNITION' ? 'Face Match' : 'Manual Override'}
                      </span>
                    </td>
                    <td className="px-6 py-3.5 font-mono text-xs text-slate-500 whitespace-nowrap">
                      {r.confidence_score !== null && r.confidence_score !== undefined
                        ? `Dist: ${r.confidence_score.toFixed(4)}`
                        : '—'}
                    </td>
                    <td className="px-6 py-3.5 whitespace-nowrap">
                      {r.status === 'EARLY_LEAVE' ? (
                        <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-amber-50 text-amber-700 border border-amber-200 whitespace-nowrap" title={r.notes || ''}>
                          <Clock className="w-3.5 h-3.5 text-amber-600" />
                          <span>Pulang Awal</span>
                        </span>
                      ) : r.status === 'LATE' ? (
                        <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-rose-50 text-rose-700 border border-rose-200 whitespace-nowrap" title={r.notes || ''}>
                          <AlertTriangle className="w-3.5 h-3.5 text-rose-600" />
                          <span>Late</span>
                        </span>
                      ) : r.status === 'TOLERATED' ? (
                        <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-amber-50 text-amber-700 border border-amber-200 whitespace-nowrap" title={r.notes || ''}>
                          <Clock className="w-3.5 h-3.5 text-amber-600" />
                          <span>Dispensasi</span>
                        </span>
                      ) : r.status === 'ON_TIME' ? (
                        <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200 whitespace-nowrap" title={r.notes || ''}>
                          <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
                          <span>On Time</span>
                        </span>
                      ) : r.attendance_type === 'CHECK_OUT' ? (
                        <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-purple-50 text-purple-700 border border-purple-200 whitespace-nowrap" title={r.notes || ''}>
                          <CheckCircle2 className="w-3.5 h-3.5 text-purple-600" />
                          <span>Sesuai Jam Pulang</span>
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-blue-50 text-blue-700 border border-blue-200 whitespace-nowrap" title={r.notes || ''}>
                          <CheckCircle2 className="w-3.5 h-3.5 text-blue-600" />
                          <span>{r.status}</span>
                        </span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {/* Pagination Bar */}
        <div className="p-4 border-t border-slate-100 flex items-center justify-between text-xs text-slate-500">
          <span>Showing {records.length} of {total} records</span>
          <div className="flex items-center gap-2">
            <button
              disabled={page <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              className="p-1.5 border border-slate-200 rounded-md disabled:opacity-40 hover:bg-slate-50 transition-colors"
            >
              <ChevronLeft className="w-4 h-4" />
            </button>
            <span className="font-semibold text-slate-700">Page {page} of {totalPages}</span>
            <button
              disabled={page >= totalPages}
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              className="p-1.5 border border-slate-200 rounded-md disabled:opacity-40 hover:bg-slate-50 transition-colors"
            >
              <ChevronRight className="w-4 h-4" />
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
