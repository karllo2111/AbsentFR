import React, { useState, useEffect, useRef, useCallback } from 'react';
import api, { formatApiError } from '../services/api';
import { useOptionalAuth } from '../context/AuthContext';
import { FaceMesh } from '@mediapipe/face_mesh';
import {
  Camera,
  CheckCircle2,
  AlertTriangle,
  XCircle,
  VideoOff,
  RefreshCw,
  Clock,
  User,
  ShieldCheck,
  LogIn,
  LogOut,
  Eye,
  Building2,
} from 'lucide-react';

// Helper to calculate Eye Aspect Ratio (EAR) from 6 landmarks per eye
function calcEyeAspectRatio(landmarks, corner1, corner2, top1, bottom1, top2, bottom2) {
  const pC1 = landmarks[corner1];
  const pC2 = landmarks[corner2];
  const pT1 = landmarks[top1];
  const pB1 = landmarks[bottom1];
  const pT2 = landmarks[top2];
  const pB2 = landmarks[bottom2];

  if (!pC1 || !pC2 || !pT1 || !pB1 || !pT2 || !pB2) return null;

  const v1 = Math.hypot(pT1.x - pB1.x, pT1.y - pB1.y);
  const v2 = Math.hypot(pT2.x - pB2.x, pT2.y - pB2.y);
  const h = Math.hypot(pC1.x - pC2.x, pC1.y - pC2.y);
  if (h <= 0.0001) return null;

  return (v1 + v2) / (2.0 * h);
}

export default function AttendanceScanner() {
  const auth = useOptionalAuth();
  const admin = auth?.admin || null;

  const videoRef = useRef(null);
  const canvasRef = useRef(null);
  const faceMeshRef = useRef(null);
  const animationFrameRef = useRef(null);

  // Stream & Camera states
  const [stream, setStream] = useState(null);
  const [cameraActive, setCameraActive] = useState(false);
  const [cameraError, setCameraError] = useState('');
  const [devices, setDevices] = useState([]);
  const [selectedDeviceId, setSelectedDeviceId] = useState('');

  // Attendance Mode: CHECK_IN (Absen Masuk) vs CHECK_OUT (Absen Keluar)
  const [attendanceType, setAttendanceType] = useState('CHECK_IN');

  // Face Detection & Blink (Liveness) states
  const [faceDetected, setFaceDetected] = useState(false);
  const [blinkCount, setBlinkCount] = useState(0);
  const [livenessVerified, setLivenessVerified] = useState(false);
  const [inCooldown, setInCooldown] = useState(false);
  const [scanning, setScanning] = useState(false);
  const [scanResult, setScanResult] = useState(null);

  // References for live loop without stale closures
  const scanningRef = useRef(false);
  const cooldownRef = useRef(false);
  const blinkCountRef = useRef(0);
  const eyeClosedRef = useRef(false);
  const lastEyeCloseTimeRef = useRef(0);
  const lastBlinkTimestampRef = useRef(0);
  const firstBlinkTimeRef = useRef(0);
  const lastFaceSeenRef = useRef(0);
  const lastProcessTimeRef = useRef(0);
  const attendanceTypeRef = useRef('CHECK_IN');
  const lastFaceSignatureRef = useRef(null);

  // Reset blink progress and liveness verification
  const resetBlinkState = useCallback(() => {
    if (blinkCountRef.current !== 0) {
      blinkCountRef.current = 0;
      setBlinkCount(0);
    }
    setLivenessVerified(false);
    eyeClosedRef.current = false;
    lastEyeCloseTimeRef.current = 0;
    lastBlinkTimestampRef.current = 0;
    firstBlinkTimeRef.current = 0;
    lastFaceSignatureRef.current = null;
  }, []);

  // Reset blink state whenever attendance mode switches (e.g. Check-In to Check-Out)
  useEffect(() => {
    attendanceTypeRef.current = attendanceType;
    resetBlinkState();
  }, [attendanceType, resetBlinkState]);

  // Manual fallback override modal states
  const [isManualModalOpen, setIsManualModalOpen] = useState(false);
  const [usersList, setUsersList] = useState([]);
  const [manualUserId, setManualUserId] = useState('');
  const [manualAttendanceType, setManualAttendanceType] = useState('CHECK_IN');
  const [manualNotes, setManualNotes] = useState('Manual verification authorized by admin');
  const [manualSubmitting, setManualSubmitting] = useState(false);
  const [manualError, setManualError] = useState('');

  // Enumerate video input devices (prioritize external USB webcam)
  const enumerateCameras = async () => {
    try {
      if (!navigator.mediaDevices?.enumerateDevices) return;
      const allDevices = await navigator.mediaDevices.enumerateDevices();
      const videoInputs = allDevices.filter((d) => d.kind === 'videoinput');
      setDevices(videoInputs);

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

  // Start webcam
  const startCamera = async (deviceIdToUse) => {
    setCameraError('');
    try {
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        throw new Error('Webcam API is unavailable. Ensure you are accessing via http://localhost or HTTPS.');
      }

      if (stream) {
        stream.getTracks().forEach((t) => t.stop());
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

      const allDevices = await navigator.mediaDevices.enumerateDevices();
      const videoInputs = allDevices.filter((d) => d.kind === 'videoinput');
      setDevices(videoInputs);
      if (!activeDeviceId && videoInputs.length > 0) {
        setSelectedDeviceId(videoInputs[0].deviceId);
      }
    } catch (err) {
      console.error('Webcam access error:', err);
      let msg = 'Camera access denied or device unavailable.';
      if (err.name === 'NotAllowedError' || err.name === 'PermissionDeniedError') {
        msg = 'Camera permission denied. Please allow camera permissions in your browser address bar.';
      } else if (err.name === 'NotFoundError' || err.name === 'DevicesNotFoundError' || err.name === 'OverconstrainedError') {
        msg = 'External webcam not detected. Please ensure the USB webcam is securely plugged in and select it from the dropdown.';
      } else if (err.name === 'NotReadableError' || err.name === 'TrackStartError') {
        msg = 'Webcam is in use by another application (Zoom, Teams, Meet, OBS, etc.).';
      } else if (err.message) {
        msg = err.message;
      }
      setCameraError(msg);
      setCameraActive(false);
    }
  };

  const stopCamera = () => {
    if (stream) {
      stream.getTracks().forEach((t) => t.stop());
      setStream(null);
    }
    setCameraActive(false);
  };

  // Sync stream to video element
  useEffect(() => {
    if (videoRef.current && stream) {
      videoRef.current.srcObject = stream;
      videoRef.current.play().catch(() => {});
    }
  }, [stream, cameraActive]);

  // Capture frame as base64 string
  const captureFrame = () => {
    if (!videoRef.current || !canvasRef.current) return null;
    const video = videoRef.current;
    const canvas = canvasRef.current;
    canvas.width = video.videoWidth || 640;
    canvas.height = video.videoHeight || 480;
    const ctx = canvas.getContext('2d');
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    return canvas.toDataURL('image/jpeg', 0.90);
  };

  // Perform face recognition scan (Strict: ONLY allowed if 2 blinks verified)
  const performScan = useCallback(async () => {
    if (scanningRef.current || !cameraActive) return;
    if (blinkCountRef.current < 2) return;

    const frameBase64 = captureFrame();
    if (!frameBase64) return;

    scanningRef.current = true;
    setScanning(true);

    try {
      const activeType = attendanceTypeRef.current;
      const res = await api.post('/attendance/recognize', {
        image: frameBase64,
        session_code: 'REGULAR',
        attendance_type: activeType,
      });
      setScanResult(res.data);
    } catch (err) {
      console.error('Scan error:', err);
      setScanResult({
        success: false,
        status: 'NETWORK_ERROR',
        message: 'Could not connect to facial recognition service.',
      });
    } finally {
      scanningRef.current = false;
      setScanning(false);

      // Enter cooldown for 4.5 seconds so user sees result and doesn't immediately rescan
      cooldownRef.current = true;
      setInCooldown(true);

      setTimeout(() => {
        cooldownRef.current = false;
        setInCooldown(false);
        resetBlinkState();
      }, 4500);
    }
  }, [cameraActive, resetBlinkState]);

  // Initialize MediaPipe FaceMesh for Real-time Blink & Face Detection
  useEffect(() => {
    let faceMesh = null;
    try {
      faceMesh = new FaceMesh({
        locateFile: (file) => `/mediapipe/${file}`,
      });

      faceMesh.setOptions({
        maxNumFaces: 2,
        refineLandmarks: true,
        minDetectionConfidence: 0.5,
        minTrackingConfidence: 0.5,
      });

      faceMesh.onResults((results) => {
        const now = Date.now();

        // 1. Check if face is present and solitary
        if (!results.multiFaceLandmarks || results.multiFaceLandmarks.length === 0) {
          setFaceDetected(false);
          // Mukanya hilang dari kamera -> langsung reset kedipan seketika
          resetBlinkState();
          return;
        }

        if (results.multiFaceLandmarks.length > 1) {
          // Lebih dari 1 wajah terdeteksi (ada orang lain masuk frame) -> reset kedipan demi keamanan
          setFaceDetected(false);
          resetBlinkState();
          return;
        }

        lastFaceSeenRef.current = now;
        setFaceDetected(true);

        // Don't calculate blinks while scanning or in cooldown
        if (scanningRef.current || cooldownRef.current) {
          return;
        }

        const landmarks = results.multiFaceLandmarks[0];

        // 2. Deteksi pergantian wajah / perpindahan drastis (Face swap / sudden shift)
        const nose = landmarks[1];
        const leftCheek = landmarks[234];
        const rightCheek = landmarks[454];
        const leftOuterEye = landmarks[33];
        const rightOuterEye = landmarks[263];

        if (nose && leftCheek && rightCheek && leftOuterEye && rightOuterEye) {
          const faceWidth = Math.hypot(rightCheek.x - leftCheek.x, rightCheek.y - leftCheek.y);
          const iod = Math.hypot(rightOuterEye.x - leftOuterEye.x, rightOuterEye.y - leftOuterEye.y);

          if (lastFaceSignatureRef.current) {
            const prev = lastFaceSignatureRef.current;
            const distShift = Math.hypot(nose.x - prev.x, nose.y - prev.y);
            const widthRatio = prev.width > 0 ? Math.abs(faceWidth - prev.width) / prev.width : 0;
            const iodRatio = prev.iod > 0 ? Math.abs(iod - prev.iod) / prev.iod : 0;

            // Jika posisi hidung melompat > 0.12 atau ukuran wajah berubah > 28% -> Wajah berganti
            if (distShift > 0.12 || widthRatio > 0.28 || iodRatio > 0.28) {
              resetBlinkState();
            }
          }

          lastFaceSignatureRef.current = {
            x: nose.x,
            y: nose.y,
            width: faceWidth,
            iod: iod,
          };
        }

        // 3. Calculate EAR for left and right eyes
        // Left Eye: corners (33, 133), vertical pairs (160, 144), (158, 153)
        // Right Eye: corners (263, 362), vertical pairs (385, 380), (387, 373)
        const leftEAR = calcEyeAspectRatio(landmarks, 33, 133, 160, 144, 158, 153);
        const rightEAR = calcEyeAspectRatio(landmarks, 263, 362, 385, 380, 387, 373);

        if (leftEAR !== null && rightEAR !== null) {
          const avgEAR = (leftEAR + rightEAR) / 2.0;

          // Blink State Machine:
          // EAR < 0.21 -> Closed eye
          // EAR > 0.26 -> Open eye
          if (!eyeClosedRef.current && avgEAR < 0.21) {
            // EYES CLOSED
            eyeClosedRef.current = true;
            lastEyeCloseTimeRef.current = now;
          } else if (eyeClosedRef.current && avgEAR > 0.26) {
            // EYES REOPENED -> 1 Blink completed!
            eyeClosedRef.current = false;
            const blinkDuration = now - lastEyeCloseTimeRef.current;

            // Normal human blink duration: 40ms to 900ms
            if (blinkDuration >= 40 && blinkDuration <= 900) {
              if (now - lastBlinkTimestampRef.current > 220) {
                lastBlinkTimestampRef.current = now;

                let currentCount = blinkCountRef.current + 1;

                if (currentCount === 1) {
                  firstBlinkTimeRef.current = now;
                } else if (currentCount > 1 && now - firstBlinkTimeRef.current > 6000) {
                  // Timed out between 1st and 2nd blink -> reset to 1
                  currentCount = 1;
                  firstBlinkTimeRef.current = now;
                }

                blinkCountRef.current = currentCount;
                setBlinkCount(currentCount);

                if (currentCount >= 2) {
                  // 2 BLINKS VERIFIED -> Liveness Check Passed -> Auto Scan!
                  setLivenessVerified(true);
                  performScan();
                }
              }
            }
          }
        }
      });

      faceMeshRef.current = faceMesh;
    } catch (err) {
      console.warn('FaceMesh initialization warning:', err);
    }

    return () => {
      if (faceMeshRef.current) {
        try {
          faceMeshRef.current.close();
        } catch (_) {}
      }
    };
  }, [performScan, resetBlinkState]);

  // Video processing animation loop
  useEffect(() => {
    let active = true;

    const processVideoFrame = async () => {
      if (!active) return;

      const video = videoRef.current;
      if (video && video.readyState >= 2 && faceMeshRef.current && cameraActive) {
        const now = Date.now();
        // Throttle processing to ~15 FPS (every 65ms) to keep CPU cool
        if (now - lastProcessTimeRef.current >= 65) {
          lastProcessTimeRef.current = now;
          try {
            await faceMeshRef.current.send({ image: video });
          } catch (_) {}
        }
      }

      animationFrameRef.current = requestAnimationFrame(processVideoFrame);
    };

    animationFrameRef.current = requestAnimationFrame(processVideoFrame);

    return () => {
      active = false;
      if (animationFrameRef.current) {
        cancelAnimationFrame(animationFrameRef.current);
      }
    };
  }, [cameraActive]);

  // Camera start on mount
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

  // Manual fallback override modal handlers
  const handleOpenManual = async () => {
    setManualError('');
    setManualAttendanceType(attendanceType);
    setIsManualModalOpen(true);
    try {
      const res = await api.get('/users?limit=100&is_active=true');
      setUsersList(res.data.items);
    } catch (err) {
      setManualError('Failed to load active users for manual check-in.');
    }
  };

  const handleManualSubmit = async (e) => {
    e.preventDefault();
    if (!manualUserId) {
      setManualError('Please select a user to check in.');
      return;
    }
    setManualSubmitting(true);
    setManualError('');
    try {
      const res = await api.post('/attendance/manual-verify', {
        user_id: parseInt(manualUserId, 10),
        session_code: 'REGULAR',
        attendance_type: manualAttendanceType,
        notes: manualNotes,
      });
      setScanResult(res.data);
      setIsManualModalOpen(false);
    } catch (err) {
      setManualError(formatApiError(err, 'Manual attendance logging failed.'));
    } finally {
      setManualSubmitting(false);
    }
  };

  const isCheckIn = attendanceType === 'CHECK_IN';

  return (
    <div className="space-y-6 max-w-5xl mx-auto">
      <canvas ref={canvasRef} className="hidden" />

      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 pb-2 border-b border-slate-200/60">
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="text-2xl font-bold text-slate-900 tracking-tight">Attendance Kiosk</h1>
            {admin?.username && (
              <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-blue-50 text-blue-700 border border-blue-200/70">
                <Building2 className="w-3.5 h-3.5" />
                <span>
                  {admin.organization_name
                    ? `${admin.organization_name} (${admin.username})`
                    : `Admin: ${admin.username}`}
                </span>
              </span>
            )}
          </div>
          <p className="text-sm text-slate-500">
            Real-time biometric attendance with auto-scan &amp; 2x blink liveness verification
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          {/* Camera Device Switcher (for external USB webcams) */}
          {devices.length > 0 && (
            <div className="flex items-center gap-1.5 bg-white border border-slate-300 rounded-lg px-2.5 py-1.5 shadow-2xs">
              <Camera className={`w-3.5 h-3.5 ${isCheckIn ? 'text-blue-600' : 'text-purple-600'} flex-shrink-0`} />
              <select
                value={selectedDeviceId}
                onChange={(e) => {
                  const newId = e.target.value;
                  setSelectedDeviceId(newId);
                  startCamera(newId);
                }}
                className="bg-transparent text-xs font-semibold text-slate-700 focus:outline-none cursor-pointer max-w-[190px] truncate"
                title="Select Webcam (Built-in or External USB)"
              >
                {devices.map((dev, idx) => (
                  <option key={dev.deviceId || idx} value={dev.deviceId}>
                    {dev.label || `Camera ${idx + 1}`}
                  </option>
                ))}
              </select>
            </div>
          )}

          <button
            onClick={handleOpenManual}
            className="inline-flex items-center gap-2 px-3.5 py-2 bg-white border border-slate-300 text-slate-700 rounded-lg text-xs font-semibold hover:bg-slate-50 transition-colors shadow-2xs cursor-pointer"
          >
            <ShieldCheck className="w-4 h-4 text-slate-600" />
            <span>Manual Override</span>
          </button>
        </div>
      </div>

      {/* Attendance Mode Switcher: Absen Masuk vs Absen Keluar */}
      <div className="bg-white p-2 rounded-2xl border border-slate-200/80 shadow-2xs">
        <div className="grid grid-cols-2 gap-2">
          <button
            type="button"
            onClick={() => {
              if (attendanceType !== 'CHECK_IN') {
                setAttendanceType('CHECK_IN');
                resetBlinkState();
              }
            }}
            className={`flex items-center justify-center gap-2.5 py-3 px-4 rounded-xl text-xs sm:text-sm font-bold transition-all cursor-pointer ${
              isCheckIn
                ? 'bg-blue-600 text-white shadow-md ring-2 ring-blue-500/30'
                : 'bg-slate-100 text-slate-600 hover:bg-slate-200/70 hover:text-slate-900'
            }`}
          >
            <LogIn className="w-4 h-4" />
            <span>Absen Masuk (Check-In)</span>
          </button>

          <button
            type="button"
            onClick={() => {
              if (attendanceType !== 'CHECK_OUT') {
                setAttendanceType('CHECK_OUT');
                resetBlinkState();
              }
            }}
            className={`flex items-center justify-center gap-2.5 py-3 px-4 rounded-xl text-xs sm:text-sm font-bold transition-all cursor-pointer ${
              !isCheckIn
                ? 'bg-purple-600 text-white shadow-md ring-2 ring-purple-500/30'
                : 'bg-slate-100 text-slate-600 hover:bg-slate-200/70 hover:text-slate-900'
            }`}
          >
            <LogOut className="w-4 h-4" />
            <span>Absen Keluar (Check-Out)</span>
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
        {/* Camera Feed Column */}
        <div className="lg:col-span-7 space-y-4">
          <div className="bg-slate-950 rounded-2xl overflow-hidden shadow-lg relative aspect-4/3 flex items-center justify-center border border-slate-800">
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
                {/* Face Scanning Frame Guide with dynamic color */}
                <div className="absolute inset-0 pointer-events-none flex flex-col items-center justify-center">
                  <div
                    className={`relative w-64 h-80 border-2 rounded-3xl overflow-hidden flex items-center justify-center shadow-[0_0_0_9999px_rgba(15,23,42,0.45)] transition-colors duration-300 ${
                      livenessVerified || scanning
                        ? 'border-emerald-400'
                        : blinkCount === 1
                        ? 'border-amber-400'
                        : faceDetected
                        ? isCheckIn
                          ? 'border-blue-400/90'
                          : 'border-purple-400/90'
                        : 'border-slate-500/70'
                    }`}
                  >
                    {/* Scanning radar line animation */}
                    {scanning && (
                      <div className="absolute inset-x-0 h-1 bg-gradient-to-r from-transparent via-emerald-400 to-transparent animate-bounce" />
                    )}

                    {/* Corner Guides */}
                    <div className="absolute top-2 left-2 w-4 h-4 border-t-2 border-l-2 border-inherit" />
                    <div className="absolute top-2 right-2 w-4 h-4 border-t-2 border-r-2 border-inherit" />
                    <div className="absolute bottom-2 left-2 w-4 h-4 border-b-2 border-l-2 border-inherit" />
                    <div className="absolute bottom-2 right-2 w-4 h-4 border-b-2 border-r-2 border-inherit" />
                  </div>

                  {/* Dynamic Instruction Overlay */}
                  <div className="mt-3 text-xs font-semibold px-3 py-1.5 rounded-lg backdrop-blur-md shadow-md text-white transition-all">
                    {scanning ? (
                      <span className="bg-emerald-600/90 px-3 py-1 rounded-md">
                        Menganalisis wajah biometrik...
                      </span>
                    ) : inCooldown ? (
                      <span className="bg-slate-900/85 px-3 py-1 rounded-md">
                        ✓ Absensi dicatat. Siap untuk orang berikutnya...
                      </span>
                    ) : !faceDetected ? (
                      <span className="bg-slate-900/85 px-3 py-1 rounded-md">
                        Posisikan wajah Anda di dalam bingkai
                      </span>
                    ) : blinkCount === 0 ? (
                      <span className="bg-slate-900/85 px-3 py-1 rounded-md flex items-center gap-1.5">
                        <Eye className="w-3.5 h-3.5 text-blue-400 animate-pulse" />
                        <span>Wajah terdeteksi — Kedipkan mata 2x untuk scan</span>
                      </span>
                    ) : blinkCount === 1 ? (
                      <span className="bg-amber-600/90 px-3 py-1 rounded-md flex items-center gap-1.5">
                        <Eye className="w-3.5 h-3.5 text-white" />
                        <span>Kedip 1x terdeteksi! Kedipkan sekali lagi...</span>
                      </span>
                    ) : (
                      <span className="bg-emerald-600/90 px-3 py-1 rounded-md flex items-center gap-1.5">
                        <CheckCircle2 className="w-3.5 h-3.5 text-white" />
                        <span>Kedip 2x valid! Memindai otomatis...</span>
                      </span>
                    )}
                  </div>
                </div>

                {/* Top-Left Mode Indicator */}
                <div className="absolute top-4 left-4 flex items-center gap-2">
                  <div
                    className={`flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-bold text-white backdrop-blur-md shadow-xs ${
                      isCheckIn ? 'bg-blue-600/90' : 'bg-purple-600/90'
                    }`}
                  >
                    {isCheckIn ? <LogIn className="w-3.5 h-3.5" /> : <LogOut className="w-3.5 h-3.5" />}
                    <span>{isCheckIn ? 'Absen Masuk' : 'Absen Keluar'}</span>
                  </div>
                </div>

                {/* Top-Right Blink Counter Indicators (Liveness check) */}
                <div className="absolute top-4 right-4 flex items-center gap-2 bg-slate-900/85 px-3 py-1.5 rounded-full text-xs font-medium text-white backdrop-blur-md shadow-xs border border-white/10">
                  <span className="text-[11px] text-slate-300 font-semibold">Kedip (2x):</span>
                  <div className="flex items-center gap-1">
                    <span
                      className={`w-2.5 h-2.5 rounded-full transition-colors ${
                        blinkCount >= 1 ? 'bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.8)]' : 'bg-slate-600'
                      }`}
                    />
                    <span
                      className={`w-2.5 h-2.5 rounded-full transition-colors ${
                        blinkCount >= 2 ? 'bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.8)]' : 'bg-slate-600'
                      }`}
                    />
                  </div>
                  <span className="font-mono text-xs font-bold text-emerald-300">{blinkCount}/2</span>
                </div>
              </>
            ) : (
              <div className="text-center p-8 text-slate-400">
                <VideoOff className="w-12 h-12 mx-auto mb-3 opacity-40 text-rose-400" />
                <p className="text-sm font-semibold text-slate-200">Kamera Terputus</p>
                <p className="text-xs text-slate-400 mt-1 max-w-sm mx-auto">
                  {cameraError || 'Mohon izinkan akses webcam pada browser Anda.'}
                </p>
                <div className="mt-4 flex flex-wrap items-center justify-center gap-2.5">
                  <button
                    onClick={() => startCamera(selectedDeviceId)}
                    className="px-4 py-2 bg-blue-600 text-white rounded-lg text-xs font-semibold hover:bg-blue-700 transition-colors shadow-sm cursor-pointer"
                  >
                    Restart Webcam
                  </button>
                  {devices.length > 1 && (
                    <select
                      value={selectedDeviceId}
                      onChange={(e) => {
                        const newId = e.target.value;
                        setSelectedDeviceId(newId);
                        startCamera(newId);
                      }}
                      className="px-3 py-2 bg-slate-800 text-slate-200 border border-slate-700 rounded-lg text-xs font-semibold hover:bg-slate-700 transition-colors shadow-sm cursor-pointer"
                    >
                      {devices.map((dev, idx) => (
                        <option key={dev.deviceId || idx} value={dev.deviceId}>
                          {dev.label || `Camera ${idx + 1}`}
                        </option>
                      ))}
                    </select>
                  )}
                </div>
              </div>
            )}
          </div>
        </div>

        {/* Verification Result Feedback Column */}
        <div className="lg:col-span-5 space-y-4">
          <div className="bg-white p-6 rounded-2xl border border-slate-200/80 shadow-2xs space-y-5">
            <div>
              <h2 className="text-base font-bold text-slate-900">Hasil Verifikasi Absensi</h2>
              <p className="text-xs text-slate-500 mt-0.5">
                Umpan balik pencocokan biometrik real-time &amp; status absensi
              </p>
            </div>

            {!scanResult ? (
              <div className="py-12 px-6 text-center text-slate-400 border-2 border-dashed border-slate-200 rounded-xl">
                <Camera className="w-10 h-10 mx-auto mb-2 opacity-30" />
                <p className="text-sm font-semibold text-slate-600">Menunggu Pemindaian Wajah</p>
                <p className="text-xs text-slate-400 mt-1">
                  Arahkan wajah ke kamera dan kedipkan mata 2 kali untuk absensi otomatis.
                </p>
              </div>
            ) : scanResult.status === 'SUCCESS' ? (
              /* Success State */
              (() => {
                const rec = scanResult.record;
                const isCheckOutRecord = rec?.attendance_type === 'CHECK_OUT';
                const status = rec?.status;
                const isEarlyLeave = status === 'EARLY_LEAVE';
                const isLate = status === 'LATE';
                const isTolerated = status === 'TOLERATED';

                const cardConfig = isCheckOutRecord
                  ? isEarlyLeave
                    ? {
                        container: 'bg-amber-50/90 border-amber-200',
                        iconBg: 'bg-amber-600',
                        icon: <LogOut className="w-6 h-6" />,
                        subtitle: 'Absen Keluar (Pulang Lebih Awal)',
                        subtitleColor: 'text-amber-800',
                        badge: 'bg-amber-100 text-amber-800',
                        badgeText: 'PULANG AWAL (Early Leave)',
                        innerBorder: 'border-amber-100',
                        metricColor: 'text-amber-600',
                      }
                    : {
                        container: 'bg-purple-50/90 border-purple-200',
                        iconBg: 'bg-purple-600',
                        icon: <LogOut className="w-6 h-6" />,
                        subtitle: 'Absen Keluar Berhasil (Sesuai Jam Pulang)',
                        subtitleColor: 'text-purple-800',
                        badge: 'bg-purple-100 text-purple-800',
                        badgeText: 'CHECK-OUT (Sesuai Jadwal)',
                        innerBorder: 'border-purple-100',
                        metricColor: 'text-purple-600',
                      }
                  : isLate
                  ? {
                      container: 'bg-rose-50/90 border-rose-200',
                      iconBg: 'bg-rose-600',
                      icon: <XCircle className="w-6 h-6" />,
                      subtitle: 'Absen Masuk Tercatat (Terlambat)',
                      subtitleColor: 'text-rose-800',
                      badge: 'bg-rose-100 text-rose-800',
                      badgeText: 'LATE (Terlambat)',
                      innerBorder: 'border-rose-100',
                      metricColor: 'text-rose-600',
                    }
                  : isTolerated
                  ? {
                      container: 'bg-amber-50/90 border-amber-200',
                      iconBg: 'bg-amber-500',
                      icon: <Clock className="w-6 h-6" />,
                      subtitle: 'Absen Masuk Tercatat (Masa Toleransi)',
                      subtitleColor: 'text-amber-800',
                      badge: 'bg-amber-100 text-amber-800',
                      badgeText: 'TOLERATED (Dispensasi)',
                      innerBorder: 'border-amber-100',
                      metricColor: 'text-amber-600',
                    }
                  : {
                      container: 'bg-emerald-50/80 border-emerald-200',
                      iconBg: 'bg-emerald-600',
                      icon: <CheckCircle2 className="w-6 h-6" />,
                      subtitle: 'Absen Masuk Tercatat (Tepat Waktu)',
                      subtitleColor: 'text-emerald-700',
                      badge: 'bg-emerald-100 text-emerald-800',
                      badgeText: 'ON TIME (Tepat Waktu)',
                      innerBorder: 'border-emerald-100',
                      metricColor: 'text-emerald-600',
                    };

                return (
                  <div className={`${cardConfig.container} border rounded-2xl p-5 space-y-4`}>
                    <div className="flex items-center gap-3">
                      <div className={`w-10 h-10 rounded-xl ${cardConfig.iconBg} text-white flex items-center justify-center shadow-xs`}>
                        {cardConfig.icon}
                      </div>
                      <div>
                        <h3 className="font-bold text-slate-900 text-base">{scanResult.matched_user_name}</h3>
                        <span className={`inline-flex items-center gap-1 text-xs font-semibold ${cardConfig.subtitleColor}`}>
                          {cardConfig.subtitle}
                        </span>
                      </div>
                    </div>

                    {rec && (
                      <div className={`bg-white p-4 rounded-xl border ${cardConfig.innerBorder} space-y-2 text-xs`}>
                        <div className="flex justify-between py-1 border-b border-slate-100">
                          <span className="text-slate-500">Nomor Identitas:</span>
                          <strong className="font-mono text-slate-800">{rec.identity_number}</strong>
                        </div>
                        <div className="flex justify-between py-1 border-b border-slate-100">
                          <span className="text-slate-500">Departemen:</span>
                          <span className="text-slate-800 font-medium">{rec.department || '—'}</span>
                        </div>
                        <div className="flex justify-between py-1 border-b border-slate-100">
                          <span className="text-slate-500">Tipe Absen:</span>
                          <span className="font-semibold text-slate-900">
                            {rec.attendance_type === 'CHECK_OUT' ? 'Absen Keluar (Pulang)' : 'Absen Masuk'}
                          </span>
                        </div>
                        <div className="flex justify-between py-1 border-b border-slate-100">
                          <span className="text-slate-500">Status:</span>
                          <span className={`font-semibold px-2 py-0.5 rounded text-xs ${cardConfig.badge}`}>
                            {cardConfig.badgeText}
                          </span>
                        </div>
                        <div className="flex justify-between py-1 border-b border-slate-100">
                          <span className="text-slate-500">
                            {rec.attendance_type === 'CHECK_OUT' ? 'Waktu Keluar:' : 'Waktu Masuk:'}
                          </span>
                          <span className="font-mono font-semibold text-slate-900">
                            {new Date(rec.attendance_type === 'CHECK_OUT' && rec.check_out_at ? rec.check_out_at : rec.check_in_at).toLocaleTimeString()}
                          </span>
                        </div>
                        <div className="flex justify-between py-1">
                          <span className="text-slate-500">Metrik Kemiripan:</span>
                          <span className={`font-mono text-xs ${cardConfig.metricColor} font-semibold`}>
                            Cosine Distance: {scanResult.confidence_score ?? '0.000'}
                          </span>
                        </div>
                      </div>
                    )}
                  </div>
                );
              })()
            ) : scanResult.status === 'ALREADY_RECORDED' ? (
              /* Duplicate Attendance State */
              <div className="bg-amber-50/90 border border-amber-200 rounded-2xl p-5 space-y-3">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 rounded-xl bg-amber-500 text-white flex items-center justify-center">
                    <AlertTriangle className="w-6 h-6" />
                  </div>
                  <div>
                    <h3 className="font-bold text-slate-900 text-base">Absensi Sudah Dicatat</h3>
                    <p className="text-xs text-amber-800">{scanResult.message}</p>
                  </div>
                </div>

                {scanResult.record && (
                  <div className="bg-white p-3.5 rounded-xl border border-amber-200/60 text-xs text-slate-600 space-y-1">
                    <p>Karyawan: <strong className="text-slate-800">{scanResult.record.user_name}</strong></p>
                    <p>Waktu tercatat: <strong className="font-mono text-slate-800">{new Date(scanResult.record.check_in_at).toLocaleTimeString()}</strong></p>
                  </div>
                )}
              </div>
            ) : (
              /* Rejection or Error State */
              <div className="bg-rose-50 border border-rose-200 rounded-2xl p-5 space-y-3">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 rounded-xl bg-rose-600 text-white flex items-center justify-center">
                    <XCircle className="w-6 h-6" />
                  </div>
                  <div>
                    <h3 className="font-bold text-slate-900 text-base">Wajah Tidak Dikenali</h3>
                    <p className="text-xs text-rose-700">{scanResult.message}</p>
                  </div>
                </div>

                <div className="bg-white p-3.5 rounded-xl border border-rose-100 text-xs text-slate-600 space-y-2">
                  <p className="font-semibold text-slate-800">Petunjuk:</p>
                  <ul className="list-disc pl-4 space-y-1 text-slate-500">
                    <li>Pastikan pencahayaan cukup dan wajah menghadap langsung ke kamera.</li>
                    <li>Lepaskan kacamata hitam atau masker yang menutupi wajah.</li>
                    <li>Kedipkan mata 2 kali di depan kamera untuk memindai otomatis.</li>
                    <li>Administrator dapat menggunakan Manual Fallback Override jika diperlukan.</li>
                  </ul>
                </div>

                <button
                  type="button"
                  onClick={() => {
                    setScanResult(null);
                    resetBlinkState();
                  }}
                  className="w-full py-2 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-lg text-xs font-semibold transition-colors cursor-pointer"
                >
                  Tutup Hasil &amp; Mulai Ulang
                </button>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Manual Fallback Modal */}
      {isManualModalOpen && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 backdrop-blur-2xs flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-md w-full p-6 shadow-xl border border-slate-100">
            <div className="w-10 h-10 rounded-xl bg-purple-50 text-purple-600 flex items-center justify-center mb-3">
              <ShieldCheck className="w-5 h-5" />
            </div>
            <h2 className="text-lg font-bold text-slate-900">Manual Attendance Override</h2>
            <p className="text-xs text-slate-500 mb-4">
              Authorize attendance for a verified individual when facial recognition fails or hardware is unavailable.
            </p>

            {manualError && (
              <div className="mb-4 p-3 bg-rose-50 border border-rose-200 rounded-lg text-rose-700 text-xs">
                {manualError}
              </div>
            )}

            <form onSubmit={handleManualSubmit} className="space-y-4 text-sm">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Attendance Type *</label>
                <div className="grid grid-cols-2 gap-2">
                  <button
                    type="button"
                    onClick={() => setManualAttendanceType('CHECK_IN')}
                    className={`py-2 px-3 rounded-lg text-xs font-semibold border transition-all ${
                      manualAttendanceType === 'CHECK_IN'
                        ? 'bg-blue-50 border-blue-500 text-blue-700 font-bold'
                        : 'border-slate-200 text-slate-600 hover:bg-slate-50'
                    }`}
                  >
                    Absen Masuk (Check-In)
                  </button>
                  <button
                    type="button"
                    onClick={() => setManualAttendanceType('CHECK_OUT')}
                    className={`py-2 px-3 rounded-lg text-xs font-semibold border transition-all ${
                      manualAttendanceType === 'CHECK_OUT'
                        ? 'bg-purple-50 border-purple-500 text-purple-700 font-bold'
                        : 'border-slate-200 text-slate-600 hover:bg-slate-50'
                    }`}
                  >
                    Absen Keluar (Check-Out)
                  </button>
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Select User *</label>
                <select
                  required
                  value={manualUserId}
                  onChange={(e) => setManualUserId(e.target.value)}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm bg-white focus:outline-none focus:ring-2 focus:ring-purple-500"
                >
                  <option value="">-- Choose User --</option>
                  {usersList.map((u) => (
                    <option key={u.id} value={u.id}>
                      {u.full_name} ({u.identity_number})
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Reason / Notes</label>
                <input
                  type="text"
                  value={manualNotes}
                  onChange={(e) => setManualNotes(e.target.value)}
                  placeholder="e.g. Physical verification by admin"
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-purple-500"
                />
              </div>

              <div className="flex items-center justify-end gap-3 pt-4 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setIsManualModalOpen(false)}
                  className="px-4 py-2 border border-slate-200 text-slate-700 rounded-lg text-xs font-semibold hover:bg-slate-50 transition-colors"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={manualSubmitting}
                  className="px-4 py-2 bg-purple-600 text-white rounded-lg text-xs font-semibold hover:bg-purple-700 disabled:opacity-50 transition-colors"
                >
                  {manualSubmitting
                    ? 'Logging...'
                    : manualAttendanceType === 'CHECK_OUT'
                    ? 'Confirm Manual Check-Out'
                    : 'Confirm Manual Check-In'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
