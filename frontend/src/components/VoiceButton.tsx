import { useEffect, useRef, useState } from 'react';
import { Mic, Square, Loader2 } from 'lucide-react';

interface VoiceButtonProps {
  disabled: boolean;
  isProcessing: boolean;
  onRecordingComplete: (blob: Blob) => void;
  onError: (message: string) => void;
}

export default function VoiceButton({
  disabled,
  isProcessing,
  onRecordingComplete,
  onError,
}: VoiceButtonProps) {
  const [isRecording, setIsRecording] = useState(false);
  const [seconds, setSeconds] = useState(0);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const timerRef = useRef<number | null>(null);

  useEffect(() => {
    return () => {
      if (timerRef.current) window.clearInterval(timerRef.current);
      streamRef.current?.getTracks().forEach((t) => t.stop());
    };
  }, []);

  const stopRecording = () => {
    if (timerRef.current) {
      window.clearInterval(timerRef.current);
      timerRef.current = null;
    }
    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== 'inactive') {
      mediaRecorderRef.current.stop();
    }
    setIsRecording(false);
  };

  const startRecording = async () => {
    try {
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        onError('Microphone access is not supported in this browser.');
        return;
      }
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;

      const mimeType = MediaRecorder.isTypeSupported('audio/webm;codecs=opus')
        ? 'audio/webm;codecs=opus'
        : MediaRecorder.isTypeSupported('audio/webm')
          ? 'audio/webm'
          : '';

      const recorder = mimeType ? new MediaRecorder(stream, { mimeType }) : new MediaRecorder(stream);
      chunksRef.current = [];
      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) chunksRef.current.push(e.data);
      };
      recorder.onstop = () => {
        const blob = new Blob(chunksRef.current, { type: recorder.mimeType || 'audio/webm' });
        stream.getTracks().forEach((t) => t.stop());
        streamRef.current = null;
        setSeconds(0);
        if (blob.size > 200) {
          onRecordingComplete(blob);
        } else {
          onError('Recording was too short. Please speak for at least 1 second.');
        }
      };

      mediaRecorderRef.current = recorder;
      recorder.start();
      setSeconds(0);
      setIsRecording(true);
      timerRef.current = window.setInterval(() => setSeconds((s) => s + 1), 1000);
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Unable to access microphone.');
    }
  };

  const handleClick = () => {
    if (isRecording) stopRecording();
    else void startRecording();
  };

  return (
    <button
      type="button"
      onClick={handleClick}
      disabled={disabled || isProcessing}
      title={isRecording ? 'Click to stop and send voice message' : 'Speak your HR/IT question'}
      className={`relative flex h-11 shrink-0 items-center justify-center gap-2 rounded-xl px-3.5 text-sm font-medium transition ${
        isRecording
          ? 'bg-rose-600 text-white shadow-lg shadow-rose-900/40 ring-2 ring-rose-400/60'
          : 'border border-slate-700 bg-slate-800 text-slate-200 hover:border-indigo-500/60 hover:bg-slate-700'
      } disabled:cursor-not-allowed disabled:opacity-50`}
    >
      {isProcessing ? (
        <Loader2 className="h-4 w-4 animate-spin text-indigo-300" />
      ) : isRecording ? (
        <>
          <span className="absolute -inset-0.5 animate-ping rounded-xl bg-rose-500/20" />
          <Square className="h-3.5 w-3.5 fill-current" />
          <span className="tabular-nums text-xs">{seconds}s</span>
        </>
      ) : (
        <Mic className="h-4 w-4 text-indigo-300" />
      )}
    </button>
  );
}
