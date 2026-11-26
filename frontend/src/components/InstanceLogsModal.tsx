import { useCallback, useEffect, useState } from 'react';
import { Check, Copy, Cpu, RefreshCw, Terminal, X } from 'lucide-react';
import { api } from '../api/client';
import type { Instance, InstanceLogs } from '../types/api';

interface InstanceLogsModalProps {
  instance: Instance | null;
  onClose: () => void;
}

export function InstanceLogsModal({ instance, onClose }: InstanceLogsModalProps) {
  const [logsData, setLogsData] = useState<InstanceLogs | null>(null);
  const [viewMode, setViewMode] = useState<'logs' | 'nvidia_smi'>('logs');
  const [autoRefresh, setAutoRefresh] = useState<boolean>(true);
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState<boolean>(false);

  const fetchLogs = useCallback(async () => {
    if (!instance) return;
    setLoading(true);
    setError(null);
    try {
      const res = await api.getInstanceLogs(instance.id, 200);
      setLogsData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Error al obtener logs del contenedor');
    } finally {
      setLoading(false);
    }
  }, [instance]);

  useEffect(() => {
    if (!instance) {
      setLogsData(null);
      return;
    }
    setViewMode('logs');
    void fetchLogs();
  }, [instance, fetchLogs]);

  useEffect(() => {
    if (!instance || !autoRefresh) return;
    const timer = setInterval(() => {
      void fetchLogs();
    }, 5000);
    return () => clearInterval(timer);
  }, [instance, autoRefresh, fetchLogs]);

  if (!instance) return null;

  const displayedText =
    viewMode === 'nvidia_smi'
      ? logsData?.nvidia_smi || ''
      : logsData?.logs || '';

  const handleCopy = async () => {
    if (!displayedText) return;
    try {
      await navigator.clipboard.writeText(displayedText);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // ignore clipboard errors
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-slate-950/85 backdrop-blur-sm flex items-center justify-center p-4">
      <div className="bg-slate-900 border border-slate-700/80 rounded-2xl w-full max-w-5xl shadow-2xl overflow-hidden flex flex-col max-h-[88vh]">
        {/* Terminal Top Bar */}
        <div className="px-5 py-3.5 bg-slate-950 border-b border-slate-800 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3 min-w-0">
            <div className="flex items-center gap-1.5 shrink-0">
              <span className="w-3 h-3 rounded-full bg-rose-500/80" />
              <span className="w-3 h-3 rounded-full bg-amber-500/80" />
              <span className="w-3 h-3 rounded-full bg-emerald-500/80" />
            </div>
            <div className="min-w-0">
              <h3 className="text-sm font-mono font-semibold text-white flex items-center gap-2 truncate">
                <Terminal className="w-4 h-4 text-cyan-400 shrink-0" />
                root@{instance.hostname} — Instancia #{instance.id}
              </h3>
              <p className="text-[11px] font-mono text-slate-400 truncate">
                {logsData?.gpu_summary || `${instance.num_gpus}x ${instance.gpu_name}`} · {instance.docker_image}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2 flex-wrap">
            {/* Switch Consola / nvidia-smi */}
            <div className="inline-flex rounded-lg bg-slate-900 border border-slate-800 p-0.5 text-xs">
              <button
                type="button"
                onClick={() => setViewMode('logs')}
                className={`px-3 py-1 rounded-md font-medium transition-colors ${
                  viewMode === 'logs'
                    ? 'bg-indigo-600 text-white'
                    : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                Consola Completa
              </button>
              <button
                type="button"
                onClick={() => setViewMode('nvidia_smi')}
                className={`inline-flex items-center gap-1 px-3 py-1 rounded-md font-medium transition-colors ${
                  viewMode === 'nvidia_smi'
                    ? 'bg-emerald-600 text-white'
                    : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                <Cpu className="w-3.5 h-3.5" />
                nvidia-smi
              </button>
            </div>

            <label className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-slate-900 border border-slate-800 text-xs text-slate-300 cursor-pointer">
              <input
                type="checkbox"
                checked={autoRefresh}
                onChange={(e) => setAutoRefresh(e.target.checked)}
                className="rounded border-slate-700 bg-slate-950 text-cyan-500"
              />
              Auto 5s
            </label>

            <button
              type="button"
              onClick={() => void fetchLogs()}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs text-slate-200 border border-slate-700"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin text-cyan-400' : ''}`} />
              Refrescar
            </button>

            <button
              type="button"
              onClick={() => void handleCopy()}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs text-slate-200 border border-slate-700"
            >
              {copied ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
              {copied ? 'Copiado' : 'Copiar'}
            </button>

            <button
              type="button"
              onClick={onClose}
              className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        </div>

        {/* Terminal Body */}
        <div className="flex-1 overflow-auto bg-[#070b14] p-5 font-mono text-xs leading-relaxed">
          {error ? (
            <div className="p-4 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-300">
              {error}
            </div>
          ) : !logsData && loading ? (
            <div className="text-slate-400 animate-pulse">Conectando con el daemon del contenedor...</div>
          ) : (
            <pre className="text-emerald-300/95 whitespace-pre overflow-x-auto select-text">
              {displayedText}
            </pre>
          )}
        </div>

        {/* Status Footer */}
        <div className="px-5 py-2.5 bg-slate-950 border-t border-slate-800 flex items-center justify-between text-[11px] font-mono text-slate-400">
          <span>
            Estado:{' '}
            <strong className={instance.status === 'running' ? 'text-emerald-400' : 'text-amber-400'}>
              {instance.status.toUpperCase()}
            </strong>{' '}
            · SSH: ssh -p {instance.ssh_port} root@{instance.ssh_host}
          </span>
          <span>
            {logsData
              ? `Actualizado: ${new Date(logsData.generated_at).toLocaleTimeString()}`
              : 'Sincronizando...'}
          </span>
        </div>
      </div>
    </div>
  );
}
