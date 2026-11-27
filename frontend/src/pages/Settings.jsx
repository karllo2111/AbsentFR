import React, { useState, useEffect } from 'react';
import api, { formatApiError } from '../services/api';
import {
  Settings as SettingsIcon,
  Sliders,
  Shield,
  Clock,
  Info,
  CheckCircle2,
  AlertCircle,
  Save,
  Lock,
  Layers,
} from 'lucide-react';

export default function Settings() {
  const [settingsData, setSettingsData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');

  // Editable fields
  const [threshold, setThreshold] = useState(0.40);
  const [sessionCode, setSessionCode] = useState('REGULAR');
  const [antiSpoofing, setAntiSpoofing] = useState(true);
  const [blurThreshold, setBlurThreshold] = useState(25.0);
  const [workStartTime, setWorkStartTime] = useState('08:00');
  const [workEndTime, setWorkEndTime] = useState('17:00');
  const [lateTolerance, setLateTolerance] = useState(15);

  const fetchSettings = async () => {
    try {
      setLoading(true);
      const res = await api.get('/settings');
      setSettingsData(res.data);
      setThreshold(res.data.recognition_threshold);
      setSessionCode(res.data.default_session_code);
      setAntiSpoofing(res.data.enable_anti_spoofing);
      setBlurThreshold(res.data.anti_spoofing_blur_threshold ?? 25.0);
      setWorkStartTime(res.data.work_start_time || '08:00');
      setWorkEndTime(res.data.work_end_time || '17:00');
      setLateTolerance(res.data.late_tolerance_minutes ?? 15);
    } catch (err) {
      console.error('Failed to load settings:', err);
      setError('Could not load system settings from server.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchSettings();
  }, []);

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    setMessage('');
    setError('');

    try {
      const res = await api.put('/settings', {
        recognition_threshold: parseFloat(threshold),
        default_session_code: sessionCode,
        enable_anti_spoofing: antiSpoofing,
        anti_spoofing_blur_threshold: parseFloat(blurThreshold),
        work_start_time: workStartTime,
        work_end_time: workEndTime,
        late_tolerance_minutes: parseInt(lateTolerance, 10),
      });
      setSettingsData(res.data);
      setMessage('System configuration, biometric thresholds, and work schedule updated successfully.');
    } catch (err) {
      console.error('Save settings failed:', err);
      setError(formatApiError(err, 'Failed to update settings.'));
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <div className="p-12 text-center">
        <div className="w-8 h-8 border-3 border-blue-600 border-t-transparent rounded-full animate-spin mx-auto mb-2" />
        <p className="text-sm text-slate-500">Loading system settings...</p>
      </div>
    );
  }

  // Dynamic threshold sensitivity helper
  const getThresholdTier = (val) => {
    if (val < 0.35) {
      return {
        label: 'Strict (Low False Acceptance Rate, Higher Rejections)',
        color: 'text-amber-600',
        bg: 'bg-amber-50 border-amber-200',
      };
    }
    if (val <= 0.45) {
      return {
        label: 'Balanced (Recommended Baseline for Facenet512)',
        color: 'text-emerald-600',
        bg: 'bg-emerald-50 border-emerald-200',
      };
    }
    return {
      label: 'Lenient (Lower Rejections, Risk of False Match)',
      color: 'text-rose-600',
      bg: 'bg-rose-50 border-rose-200',
    };
  };

  const tier = getThresholdTier(threshold);

  return (
    <div className="space-y-6 max-w-4xl mx-auto">
      {/* Header */}
      <div className="pb-2 border-b border-slate-200/60">
        <h1 className="text-2xl font-bold text-slate-900 tracking-tight">System Settings</h1>
        <p className="text-sm text-slate-500">
          Configure facial recognition thresholds, biometric policies, and attendance parameters
        </p>
      </div>

      {message && (
        <div className="p-4 bg-emerald-50 border border-emerald-200 rounded-xl flex items-center gap-3 text-emerald-800 text-sm">
          <CheckCircle2 className="w-5 h-5 flex-shrink-0 text-emerald-600" />
          <span>{message}</span>
        </div>
      )}

      {error && (
        <div className="p-4 bg-rose-50 border border-rose-200 rounded-xl flex items-center gap-3 text-rose-700 text-sm">
          <AlertCircle className="w-5 h-5 flex-shrink-0 text-rose-600" />
          <span>{error}</span>
        </div>
      )}

      <form onSubmit={handleSave} className="space-y-6">
        {/* Biometric Threshold Tuning Card */}
        <div className="bg-white p-6 rounded-2xl border border-slate-200/80 shadow-2xs space-y-6">
          <div className="flex items-center gap-3 pb-4 border-b border-slate-100">
            <div className="w-9 h-9 rounded-lg bg-blue-50 text-blue-600 flex items-center justify-center">
              <Sliders className="w-5 h-5" />
            </div>
            <div>
              <h2 className="text-base font-bold text-slate-900">Face Recognition Decision Threshold</h2>
              <p className="text-xs text-slate-500">Tune the cosine distance acceptance boundary for Facenet512</p>
            </div>
          </div>

          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <label className="text-sm font-semibold text-slate-800">
                Cosine Distance Threshold: <span className="font-mono text-blue-600 text-base">{threshold}</span>
              </label>
              <span className={`text-xs px-2.5 py-1 rounded-md font-semibold border ${tier.bg} ${tier.color}`}>
                {tier.label}
              </span>
            </div>

            <input
              type="range"
              min="0.10"
              max="0.70"
              step="0.01"
              value={threshold}
              onChange={(e) => setThreshold(parseFloat(e.target.value))}
              className="w-full h-2 bg-slate-200 rounded-lg appearance-none cursor-pointer accent-blue-600"
            />

            <div className="flex justify-between text-[11px] font-mono text-slate-400">
              <span>0.10 (Extremely Strict)</span>
              <span>0.40 (Recommended)</span>
              <span>0.70 (Very Lenient)</span>
            </div>

            {/* FAR / FRR Explanation */}
            <div className="p-4 bg-slate-50 rounded-xl border border-slate-200/80 text-xs text-slate-600 space-y-2">
              <div className="flex items-center gap-2 font-semibold text-slate-800">
                <Info className="w-4 h-4 text-blue-600" />
                <span>FAR vs. FRR Trade-off Documentation</span>
              </div>
              <p className="leading-relaxed text-slate-500">
                {settingsData?.far_frr_explanation}
              </p>
            </div>
          </div>
        </div>

        {/* Anti-Spoofing & Liveness Card */}
        <div className="bg-white p-6 rounded-2xl border border-slate-200/80 shadow-2xs space-y-6">
          <div className="flex items-center gap-3 pb-4 border-b border-slate-100">
            <div className="w-9 h-9 rounded-lg bg-indigo-50 text-indigo-600 flex items-center justify-center">
              <Shield className="w-5 h-5" />
            </div>
            <div>
              <h2 className="text-base font-bold text-slate-900">Anti-Spoofing & Quality Checks</h2>
              <p className="text-xs text-slate-500">Prevent blurry inputs, poorly lit frames, and low-res screen re-captures</p>
            </div>
          </div>

          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm font-semibold text-slate-800">Enable Passive Blur Detection</p>
                <p className="text-xs text-slate-500">Calculates Laplacian variance on cropped face regions</p>
              </div>
              <input
                type="checkbox"
                checked={antiSpoofing}
                onChange={(e) => setAntiSpoofing(e.target.checked)}
                className="w-5 h-5 rounded border-slate-300 text-blue-600 focus:ring-blue-500 cursor-pointer"
              />
            </div>

            {antiSpoofing && (
              <div className="pt-2">
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Minimum Laplacian Blur Variance: <span className="font-mono text-blue-600">{blurThreshold}</span>
                </label>
                <input
                  type="range"
                  min="20"
                  max="200"
                  step="5"
                  value={blurThreshold}
                  onChange={(e) => setBlurThreshold(parseFloat(e.target.value))}
                  className="w-full h-2 bg-slate-200 rounded-lg appearance-none cursor-pointer accent-blue-600"
                />
                <p className="text-[11px] text-slate-400 mt-1">
                  Higher variance requires sharper focus and eliminates motion blur or pixelated screens.
                </p>
              </div>
            )}
          </div>
        </div>

        {/* Work Schedule & Attendance Policy Card */}
        <div className="bg-white p-6 rounded-2xl border border-slate-200/80 shadow-2xs space-y-6">
          <div className="flex items-center gap-3 pb-4 border-b border-slate-100">
            <div className="w-9 h-9 rounded-lg bg-amber-50 text-amber-600 flex items-center justify-center">
              <Clock className="w-5 h-5" />
            </div>
            <div>
              <h2 className="text-base font-bold text-slate-900">Work Schedule & Attendance Policy</h2>
              <p className="text-xs text-slate-500">Define official work hours and late arrival tolerance rules for attendance evaluation</p>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-6">
            <div>
              <label className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-2">
                Official Work Start Time
              </label>
              <input
                type="time"
                value={workStartTime}
                onChange={(e) => setWorkStartTime(e.target.value)}
                className="w-full px-3.5 py-2.5 border border-slate-300 rounded-lg text-sm text-slate-800 bg-white focus:outline-none focus:ring-2 focus:ring-blue-500 font-mono"
                required
              />
              <p className="text-[11px] text-slate-500 mt-1.5">
                Personnel checking in at or before this time receive an <strong className="text-emerald-600 font-semibold">ON_TIME</strong> attendance status.
              </p>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-2">
                Official Work End Time (Jam Pulang)
              </label>
              <input
                type="time"
                value={workEndTime}
                onChange={(e) => setWorkEndTime(e.target.value)}
                className="w-full px-3.5 py-2.5 border border-slate-300 rounded-lg text-sm text-slate-800 bg-white focus:outline-none focus:ring-2 focus:ring-purple-500 font-mono"
                required
              />
              <p className="text-[11px] text-slate-500 mt-1.5">
                Checking out before this time triggers an <strong className="text-amber-600 font-semibold">EARLY_LEAVE</strong> status.
              </p>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-2">
                Grace Period / Late Tolerance (Minutes)
              </label>
              <input
                type="number"
                min="0"
                max="180"
                value={lateTolerance}
                onChange={(e) => setLateTolerance(parseInt(e.target.value, 10) || 0)}
                className="w-full px-3.5 py-2.5 border border-slate-300 rounded-lg text-sm text-slate-800 bg-white focus:outline-none focus:ring-2 focus:ring-blue-500 font-mono"
                required
              />
              <p className="text-[11px] text-slate-500 mt-1.5">
                Buffer period (e.g. 15 minutes). Arrivals within this window are classified as <strong className="text-amber-700 font-semibold">TOLERATED</strong>.
              </p>
            </div>
          </div>

          {/* Dynamic Rule Summary Alert */}
          <div className="p-4 bg-slate-50 rounded-xl border border-slate-200 text-xs text-slate-800 space-y-2">
            <span className="font-semibold block text-slate-900">Attendance Classification Policy Preview:</span>
            
            {/* Check-In Tiers */}
            <div className="space-y-1">
              <span className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">Absen Masuk (Check-In Policy)</span>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5 pt-0.5 text-[11px]">
                <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-900">
                  <span className="font-bold block text-emerald-800">1. ON_TIME (On Time)</span>
                  <span>Check-in &le; {workStartTime || '08:00'} WIB</span>
                </div>
                <div className="p-3 rounded-lg bg-amber-50 border border-amber-200 text-amber-900">
                  <span className="font-bold block text-amber-800">2. TOLERATED (Grace Period)</span>
                  <span>
                    {workStartTime || '08:00'} to{' '}
                    {(() => {
                      try {
                        const [h, m] = (workStartTime || '08:00').split(':').map(Number);
                        const total = h * 60 + m + (parseInt(lateTolerance, 10) || 0);
                        const hh = String(Math.floor(total / 60) % 24).padStart(2, '0');
                        const mm = String(total % 60).padStart(2, '0');
                        return `${hh}:${mm} WIB`;
                      } catch (e) {
                        return `${workStartTime} WIB`;
                      }
                    })()}
                  </span>
                </div>
                <div className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-900">
                  <span className="font-bold block text-rose-800">3. LATE (Late Arrival)</span>
                  <span>
                    After{' '}
                    {(() => {
                      try {
                        const [h, m] = (workStartTime || '08:00').split(':').map(Number);
                        const total = h * 60 + m + (parseInt(lateTolerance, 10) || 0);
                        const hh = String(Math.floor(total / 60) % 24).padStart(2, '0');
                        const mm = String(total % 60).padStart(2, '0');
                        return `${hh}:${mm} WIB`;
                      } catch (e) {
                        return `${workStartTime} WIB`;
                      }
                    })()}
                  </span>
                </div>
              </div>
            </div>

            {/* Check-Out Tiers */}
            <div className="space-y-1 pt-1.5 border-t border-slate-200/80">
              <span className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">Absen Keluar (Check-Out Policy)</span>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 pt-0.5 text-[11px]">
                <div className="p-3 rounded-lg bg-amber-50 border border-amber-200 text-amber-900">
                  <span className="font-bold block text-amber-800">1. EARLY_LEAVE (Pulang Lebih Awal)</span>
                  <span>Check-out &lt; {workEndTime || '17:00'} WIB</span>
                </div>
                <div className="p-3 rounded-lg bg-purple-50 border border-purple-200 text-purple-900">
                  <span className="font-bold block text-purple-800">2. PRESENT (Sesuai Jam Pulang)</span>
                  <span>Check-out &ge; {workEndTime || '17:00'} WIB</span>
                </div>
              </div>
            </div>
          </div>
        </div>

        {/* Attendance Session Policy Card */}
        <div className="bg-white p-6 rounded-2xl border border-slate-200/80 shadow-2xs space-y-4">
          <div className="flex items-center gap-3 pb-4 border-b border-slate-100">
            <div className="w-9 h-9 rounded-lg bg-slate-100 text-slate-700 flex items-center justify-center">
              <Clock className="w-5 h-5" />
            </div>
            <div>
              <h2 className="text-base font-bold text-slate-900">Session Policy & Timezone</h2>
              <p className="text-xs text-slate-500">Configure attendance session code and system timing rules</p>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Default Session Code</label>
              <input
                type="text"
                required
                value={sessionCode}
                onChange={(e) => setSessionCode(e.target.value)}
                placeholder="e.g. REGULAR"
                className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
              <p className="text-[11px] text-slate-400 mt-1">
                Unique constraint prevents duplicate check-ins for the same user, date, and session code.
              </p>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Configured Timezone</label>
              <input
                type="text"
                disabled
                value={settingsData?.timezone || 'Asia/Jakarta'}
                className="w-full px-3 py-2 border border-slate-200 rounded-lg text-sm bg-slate-100 text-slate-600 cursor-not-allowed font-mono"
              />
              <p className="text-[11px] text-slate-400 mt-1">Configured in backend environment variables.</p>
            </div>
          </div>
        </div>

        {/* Biometric Privacy Statement */}
        <div className="bg-slate-50 p-6 rounded-2xl border border-slate-200 text-xs text-slate-600 space-y-2">
          <div className="flex items-center gap-2 font-semibold text-slate-800">
            <Lock className="w-4 h-4 text-blue-600" />
            <span>Biometric Data Retention & Deletion Policy</span>
          </div>
          <p className="leading-relaxed text-slate-500">
            FaceAttend complies with personal data and biometric protection best practices. Raw camera photos are processed ephemerally in RAM and immediately discarded. Only mathematical embedding vectors are encrypted and saved in MySQL. Administrators can delete any user's biometric data at any time via the User Management panel.
          </p>
        </div>

        <div className="flex justify-end">
          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center gap-2 px-6 py-2.5 bg-blue-600 text-white rounded-lg text-sm font-semibold hover:bg-blue-700 disabled:opacity-50 transition-all shadow-sm cursor-pointer"
          >
            {saving ? (
              <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" />
            ) : (
              <Save className="w-4 h-4" />
            )}
            <span>Save Settings</span>
          </button>
        </div>
      </form>
    </div>
  );
}
