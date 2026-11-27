import React, { useState, useEffect, useRef } from 'react';
import { useSearchParams, useNavigate } from 'react-router-dom';
import api from '../services/api';
import {
  Camera,
  UserCheck,
  RefreshCw,
  CheckCircle2,
  AlertCircle,
  ShieldCheck,
  VideoOff,
  Sparkles,
  ArrowRight,
  User,
} from 'lucide-react';

export default function FacialRegistration() {
  const [searchParams] = useSearchParams();
  const preselectedUserId = searchParams.get('user_id');
  const navigate = useNavigate();

  const [users, setUsers] = useState([]);
  const [selectedUserId, setSelectedUserId] = useState(preselectedUserId || '');
  const [selectedUser, setSelectedUser] = useState(null);

  // Camera states
  const videoRef = useRef(null);
  const canvasRef = useRef(null);
  const [stream, setStream] = useState(null);
  const [cameraActive, setCameraActive] = useState(false);
  const [cameraError, setCameraError] = useState('');

  // Sample capture states
  const [samples, setSamples] = useState([]);
  const [capturing, setCapturing] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');

  // Load users list
  useEffect(() => {
    const fetchUsers = async () => {
      try {
        const res = await api.get('/users?limit=100');
        setUsers(res.data.items);
        if (preselectedUserId) {
          const found = res.data.items.find((u) => u.id === parseInt(preselectedUserId, 10));
          if (found) setSelectedUser(found);
        }
      } catch (err) {
        console.error('Failed to fetch users:', err);
      }
    };
    fetchUsers();
  }, [preselectedUserId]);

  // Update selected user info
  useEffect(() => {
    if (selectedUserId) {
      const u = users.find((user) => user.id === parseInt(selectedUserId, 10));
      setSelectedUser(u || null);
    } else {
      setSelectedUser(null);
    }
  }, [selectedUserId, users]);

  // Camera device selection states (support external USB webcams)
  const [devices, setDevices] = useState([]);
  const [selectedDeviceId, setSelectedDeviceId] = useState('');

  // Enumerate video input devices
  const enumerateCameras = async () => {
    try {
      if (!navigator.mediaDevices?.enumerateDevices) return;
      const allDevices = await navigator.mediaDevices.enumerateDevices();
      const videoInputs = allDevices.filter((d) => d.kind === 'videoinput');
      setDevices(videoInputs);

      // If user hasn't selected a device yet, check if there's a USB/external camera
      if (videoInputs.length > 0 && !selectedDeviceId) {
        const usbCam = videoInputs.find(
          (d) =>
            d.label.toLowerCase().includes('usb') ||
            d.label.toLowerCase().includes('external') ||
            d.label.toLowerCase().includes('uvc') ||
            d.label.toLowerCase().includes('webcam')
        );
        const chosen = usbCam ? usbCam.deviceId : videoInputs[0].deviceId;
        setSelectedDeviceId(chosen);
        return chosen;
      }
    } catch (e) {
      console.warn('Unable to enumerate camera devices:', e);
    }
    return selectedDeviceId;
  };

  // Initialize camera with support for external USB webcams
  const startCamera = async (deviceIdToUse) => {
    setCameraError('');
    try {
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        throw new Error('Webcam API is unavailable. Ensure you are accessing via http://localhost or HTTPS.');
      }

      // Stop existing tracks before switching camera device
      if (stream) {
        stream.getTracks().forEach((track) => track.stop());
      }

      const activeDeviceId = deviceIdToUse || selectedDeviceId;
      const videoConstraints = activeDeviceId
        ? {
            deviceId: { exact: activeDeviceId },
            width: { ideal: 640 },
            height: { ideal: 480 },
          }
        : {
            width: { ideal: 640 },
            height: { ideal: 480 },
          };

      const mediaStream = await navigator.mediaDevices.getUserMedia({
        video: videoConstraints,
        audio: false,
      });

      setStream(mediaStream);
      setCameraActive(true);
      if (videoRef.current) {
        videoRef.current.srcObject = mediaStream;
        videoRef.current.play().catch(() => {});
      }

      // Re-populate device labels now that permission has been granted
      const allDevices = await navigator.mediaDevices.enumerateDevices();
      const videoInputs = allDevices.filter((d) => d.kind === 'videoinput');
      setDevices(videoInputs);
      if (!activeDeviceId && videoInputs.length > 0) {
        setSelectedDeviceId(videoInputs[0].deviceId);
      }
    } catch (err) {
      console.error('Camera access error:', err);
      let msg = 'Unable to access camera.';
      if (err.name === 'NotAllowedError' || err.name === 'PermissionDeniedError') {
        msg = 'Camera permission was denied. Please allow camera access in your browser address bar.';
      } else if (err.name === 'NotFoundError' || err.name === 'DevicesNotFoundError' || err.name === 'OverconstrainedError') {
        msg = 'External webcam not detected. Please ensure your USB webcam is securely plugged in.';
      } else if (err.name === 'NotReadableError' || err.name === 'TrackStartError') {
        msg = 'Webcam is in use by another application (Zoom, Meet, OBS, etc.).';
      } else if (err.message) {
        msg = err.message;
      }
      setCameraError(msg);
      setCameraActive(false);
    }
  };

  const stopCamera = () => {
    if (stream) {
      stream.getTracks().forEach((track) => track.stop());
      setStream(null);
    }
    setCameraActive(false);
  };

  // Sync stream whenever stream or cameraActive changes
  useEffect(() => {
    if (videoRef.current && stream) {
      videoRef.current.srcObject = stream;
      videoRef.current.play().catch(() => {});
    }
  }, [stream, cameraActive]);

  useEffect(() => {
    (async () => {
      const preferred = await enumerateCameras();
      startCamera(preferred);
    })();

    const handleDeviceChange = async () => {
      await enumerateCameras();
    };
    navigator.mediaDevices?.addEventListener('devicechange', handleDeviceChange);

    return () => {
      stopCamera();
      navigator.mediaDevices?.removeEventListener('devicechange', handleDeviceChange);
    };
  }, []);

  // Capture a single frame from video to Base64
  const captureFrame = () => {
    if (!videoRef.current || !canvasRef.current) return null;
    const video = videoRef.current;
    const canvas = canvasRef.current;
    canvas.width = video.videoWidth || 640;
    canvas.height = video.videoHeight || 480;
    const ctx = canvas.getContext('2d');
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    return canvas.toDataURL('image/jpeg', 0.92);
  };

  // Capture multiple quality samples sequentially
  const handleCaptureSamples = async () => {
    if (!cameraActive) {
      alert('Camera is not active.');
      return;
    }
    setError('');
    setResult(null);
    setCapturing(true);
    setSamples([]);

    const captured = [];
    for (let i = 0; i < 3; i++) {
      await new Promise((resolve) => setTimeout(resolve, 600));
      const frame = captureFrame();
      if (frame) captured.push(frame);
      setSamples([...captured]);
    }
    setCapturing(false);
  };

  // Submit captured samples to backend for vector embedding and MySQL registration
  const handleRegisterProfile = async () => {
    if (!selectedUserId) {
      setError('Please select a user to enroll.');
      return;
    }
    if (samples.length === 0) {
      setError('Please capture face samples first.');
      return;
    }

    setSubmitting(true);
    setError('');
    setResult(null);

    try {
      const res = await api.post('/face-profiles/register', {
        user_id: parseInt(selectedUserId, 10),
        images: samples,
      });
      setResult(res.data);
      // Update local user registered status
      setUsers((prev) =>
        prev.map((u) => (u.id === parseInt(selectedUserId, 10) ? { ...u, has_face_profile: true } : u))
      );
    } catch (err) {
      console.error('Registration failed:', err);
      let detail = err.response?.data?.detail;
      if (typeof detail === 'object') {
        detail = JSON.stringify(detail);
      }
      setError(detail || err.message || 'Face registration failed. Please ensure a single clear face is visible.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6 max-w-5xl mx-auto">
      {/* Hidden processing canvas */}
      <canvas ref={canvasRef} className="hidden" />

      {/* Header */}
      <div className="pb-2 border-b border-slate-200/60">
        <h1 className="text-2xl font-bold text-slate-900 tracking-tight">Facial Registration Studio</h1>
        <p className="text-sm text-slate-500">
          Capture multi-sample biometric facial templates and store high-dimensional embeddings in MySQL
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8">
        {/* Left Column: Live Camera & Guidance */}
        <div className="lg:col-span-7 space-y-4">
          <div className="bg-slate-900 rounded-2xl overflow-hidden shadow-md relative aspect-4/3 flex items-center justify-center border border-slate-800">
            {/* Video element always mounted to preserve ref binding */}
            <video
              ref={videoRef}
              autoPlay
              playsInline
              muted
              className={`w-full h-full object-cover transform -scale-x-100 ${cameraActive ? 'block' : 'hidden'}`}
            />

            {cameraActive ? (
              <>
                {/* Face Alignment Oval Overlay */}
                <div className="absolute inset-0 pointer-events-none flex flex-col items-center justify-center">
                  <div className="w-56 h-72 border-2 border-dashed border-blue-400/80 rounded-[50%] shadow-[0_0_0_9999px_rgba(15,23,42,0.45)] relative flex items-center justify-center">
                    <span className="text-[11px] font-semibold text-white/90 bg-slate-900/80 px-2.5 py-0.5 rounded-full backdrop-blur-2xs">
                      Align Face in Oval
                    </span>
                  </div>
                  <p className="text-xs text-slate-200 mt-3 font-medium bg-slate-900/75 px-3 py-1 rounded-md backdrop-blur-2xs">
                    Look directly at camera in good lighting
                  </p>
                </div>
              </>
            ) : (
              <div className="text-center p-8 text-slate-400">
                <VideoOff className="w-12 h-12 mx-auto mb-3 opacity-40 text-rose-400" />
                <p className="text-sm font-semibold text-slate-200">Camera Inactive</p>
                <p className="text-xs text-slate-400 mt-1 max-w-sm mx-auto">{cameraError || 'Camera stream is currently disconnected.'}</p>
                <div className="mt-4 flex flex-wrap items-center justify-center gap-2.5">
                  <button
                    onClick={() => startCamera(selectedDeviceId)}
                    className="px-4 py-2 bg-blue-600 text-white rounded-lg text-xs font-semibold hover:bg-blue-700 transition-colors shadow-sm cursor-pointer"
                  >
                    Restart Camera
                  </button>
                  {devices.length > 1 && (
                    <select
                      value={selectedDeviceId}
                      onChange={(e) => {
                        const newId = e.target.value;
                        setSelectedDeviceId(newId);
                        startCamera(newId);
                      }}
                      className="px-2.5 py-1.5 bg-slate-800 text-slate-200 border border-slate-700 rounded-lg text-xs font-medium focus:ring-1 focus:ring-blue-500 outline-none"
                    >
                      {devices.map((device, idx) => (
                        <option key={device.deviceId || idx} value={device.deviceId}>
                          {device.label || `Camera ${idx + 1}`}
                        </option>
                      ))}
                    </select>
                  )}
                </div>
              </div>
            )}
          </div>

          {/* Action Trigger Bar */}
          <div className="flex flex-wrap items-center justify-between gap-3 bg-white p-4 rounded-xl border border-slate-200/80 shadow-2xs">
            <div className="flex items-center gap-3">
              <div className="text-xs text-slate-500">
                Samples Collected: <strong className="text-slate-800">{samples.length} / 3</strong>
              </div>
              {devices.length > 0 && (
                <div className="flex items-center gap-1.5 pl-3 border-l border-slate-200">
                  <Camera className="w-3.5 h-3.5 text-slate-400" />
                  <select
                    value={selectedDeviceId}
                    onChange={(e) => {
                      const newId = e.target.value;
                      setSelectedDeviceId(newId);
                      startCamera(newId);
                    }}
                    className="text-xs bg-slate-50 text-slate-700 border border-slate-200 rounded-md px-2 py-1 focus:outline-none focus:ring-1 focus:ring-blue-500 max-w-[200px] truncate"
                    title="Select Camera / Webcam"
                  >
                    {devices.map((device, idx) => (
                      <option key={device.deviceId || idx} value={device.deviceId}>
                        {device.label || `Camera ${idx + 1}`}
                      </option>
                    ))}
                  </select>
                </div>
              )}
            </div>

            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={handleCaptureSamples}
                disabled={!cameraActive || capturing}
                className="inline-flex items-center gap-2 px-4 py-2 bg-slate-800 text-white rounded-lg text-xs font-semibold hover:bg-slate-700 disabled:opacity-50 transition-colors shadow-2xs cursor-pointer"
              >
                {capturing ? (
                  <>
                    <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                    <span>Capturing Samples...</span>
                  </>
                ) : (
                  <>
                    <Camera className="w-3.5 h-3.5" />
                    <span>{samples.length > 0 ? 'Retake Samples' : 'Capture 3 Samples'}</span>
                  </>
                )}
              </button>
            </div>
          </div>

          {/* Captured Sample Thumbnails */}
          {samples.length > 0 && (
            <div className="bg-white p-4 rounded-xl border border-slate-200/80 shadow-2xs space-y-2">
              <span className="text-xs font-semibold text-slate-700">Captured Face Samples:</span>
              <div className="grid grid-cols-3 gap-3">
                {samples.map((img, idx) => (
                  <div key={idx} className="relative rounded-lg overflow-hidden border border-slate-200 aspect-4/3 bg-slate-100">
                    <img src={img} alt={`Sample ${idx + 1}`} className="w-full h-full object-cover transform -scale-x-100" />
                    <span className="absolute bottom-1 right-1 text-[10px] bg-slate-900/80 text-white font-mono px-1.5 py-0.5 rounded">
                      Sample #{idx + 1}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Right Column: User Selection & Enrollment */}
        <div className="lg:col-span-5 space-y-6">
          <div className="bg-white p-6 rounded-2xl border border-slate-200/80 shadow-2xs space-y-5">
            <div>
              <h2 className="text-base font-bold text-slate-900">Enrollment Target</h2>
              <p className="text-xs text-slate-500 mt-0.5">Select the user account to associate with this facial representation</p>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-2">
                Select User *
              </label>
              <select
                value={selectedUserId}
                onChange={(e) => {
                  setSelectedUserId(e.target.value);
                  setResult(null);
                  setError('');
                }}
                className="w-full px-3 py-2.5 border border-slate-300 rounded-lg text-sm text-slate-800 bg-white focus:outline-none focus:ring-2 focus:ring-blue-500"
              >
                <option value="">-- Choose User --</option>
                {users.map((u) => (
                  <option key={u.id} value={u.id}>
                    {u.full_name} ({u.identity_number}) {u.has_face_profile ? '• Enrolled' : ''}
                  </option>
                ))}
              </select>
            </div>

            {selectedUser && (
              <div className="p-4 bg-slate-50 rounded-xl border border-slate-200 space-y-2 text-xs">
                <div className="flex items-center justify-between">
                  <span className="text-slate-500">Full Name:</span>
                  <strong className="text-slate-900">{selectedUser.full_name}</strong>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-slate-500">Identity ID:</span>
                  <span className="font-mono text-slate-800">{selectedUser.identity_number}</span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-slate-500">Department:</span>
                  <span className="text-slate-800">{selectedUser.department || '—'}</span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-slate-500">Current Biometric Status:</span>
                  <span className={`font-semibold ${selectedUser.has_face_profile ? 'text-emerald-600' : 'text-slate-500'}`}>
                    {selectedUser.has_face_profile ? 'Already Enrolled (Will Overwrite)' : 'Not Enrolled'}
                  </span>
                </div>
              </div>
            )}

            {error && (
              <div className="p-4 bg-rose-50 border border-rose-200 rounded-xl flex items-start gap-3 text-rose-700 text-xs">
                <AlertCircle className="w-5 h-5 flex-shrink-0 mt-0.5" />
                <div className="space-y-1">
                  <span className="font-semibold block">Registration Error</span>
                  <p>{error}</p>
                </div>
              </div>
            )}

            {result && (
              <div className="p-4 bg-emerald-50 border border-emerald-200 rounded-xl space-y-3 text-emerald-800 text-xs">
                <div className="flex items-center gap-2 font-bold text-sm text-emerald-700">
                  <CheckCircle2 className="w-5 h-5" />
                  <span>Registration Successful!</span>
                </div>
                <p>{result.message}</p>
                <div className="pt-2 border-t border-emerald-200/60 flex items-center justify-between">
                  <button
                    onClick={() => navigate('/scanner')}
                    className="inline-flex items-center gap-1.5 text-blue-700 font-semibold hover:underline"
                  >
                    <span>Test on Scanner</span>
                    <ArrowRight className="w-3.5 h-3.5" />
                  </button>
                  <button
                    onClick={() => {
                      setSamples([]);
                      setResult(null);
                      setSelectedUserId('');
                    }}
                    className="text-slate-600 hover:text-slate-900 font-medium"
                  >
                    Enroll Another User
                  </button>
                </div>
              </div>
            )}

            <button
              type="button"
              onClick={handleRegisterProfile}
              disabled={submitting || samples.length === 0 || !selectedUserId}
              className="w-full py-3 px-4 bg-blue-600 text-white rounded-xl text-sm font-semibold hover:bg-blue-700 disabled:opacity-40 transition-all shadow-sm flex items-center justify-center gap-2 cursor-pointer"
            >
              {submitting ? (
                <>
                  <RefreshCw className="w-4 h-4 animate-spin" />
                  <span>Extracting Embeddings & Saving...</span>
                </>
              ) : (
                <>
                  <UserCheck className="w-4 h-4" />
                  <span>Generate & Save Face Profile</span>
                </>
              )}
            </button>
          </div>

          {/* Biometric Security & Privacy Guidelines Card */}
          <div className="bg-slate-50 p-5 rounded-2xl border border-slate-200 text-xs text-slate-600 space-y-2">
            <div className="flex items-center gap-2 font-semibold text-slate-800">
              <ShieldCheck className="w-4 h-4 text-blue-600" />
              <span>Biometric Protection Principles</span>
            </div>
            <p className="leading-relaxed text-slate-500">
              Raw facial photographs are not permanently retained on disk. During registration, the system extracts high-dimensional feature vectors (512-dim mathematical embeddings), aggregates sample variance, and saves only the vector representation into MySQL.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
