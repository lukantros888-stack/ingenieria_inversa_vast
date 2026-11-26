import { useEffect, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  ExternalLink,
  Play,
  RefreshCw,
  Server,
  Square,
  Terminal,
  Trash2,
  Zap,
} from 'lucide-react';
import { api } from '../api/client';
import type { Instance, User } from '../types/api';
import { InstanceLogsModal } from './InstanceLogsModal';

interface InstancesViewProps {
  user: User | null;
  instances: Instance[];
  loading: boolean;
  onRefresh: () => Promise<void>;
  onOpenAuth: () => void;
  onNotify: (msg: string, type?: 'success' | 'error') => void;
}

export function InstancesView({
  user,
  instances,
  loading,
  onRefresh,
  onOpenAuth,
  onNotify,
}: InstancesViewProps) {
  const [busyId, setBusyId] = useState<number | null>(null);
  const [simulatingTick, setSimulatingTick] = useState(false);
  const [tickNowMs, setTickNowMs] = useState(Date.now());
  const [logsInstance, setLogsInstance] = useState<Instance | null>(null);

  // Reloj local cada 1s para estimar el consumo en tiempo real entre ciclos de 60s
  useEffect(() => {
    const timer = setInterval(() => setTickNowMs(Date.now()), 1000);
    return () => clearInterval(timer);
  }, []);

  if (!user) {
    return (
      <div className="bg-slate-900/70 border border-slate-800 rounded-2xl p-12 text-center space-y-4">
        <Server className="w-12 h-12 text-indigo-400 mx-auto" />
        <h2 className="text-xl font-bold text-white">Iniciá sesión para gestionar tus instancias</h2>
        <p className="text-sm text-slate-400 max-w-md mx-auto">
          Podés iniciar, detener, destruir o abrir la terminal de tus contenedores GPU y observar la facturación cada 60 segundos.
        </p>
        <button
          type="button"
          onClick={onOpenAuth}
          className="px-6 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-semibold transition-colors"
        >
          Iniciar Sesión
        </button>
      </div>
    );
  }

  const runningInstances = instances.filter((i) => i.status === 'running');
  const totalRatePerHour = runningInstances.reduce((acc, i) => acc + i.dph_total, 0);

  const handleToggleState = async (inst: Instance, nextStatus: 'running' | 'stopped') => {
    setBusyId(inst.id);
    try {
      await api.updateInstanceState(inst.id, { status: nextStatus });
      onNotify(
        nextStatus === 'running'
          ? `Instancia #${inst.id} iniciada`
          : `Instancia #${inst.id} detenida`,
        'success'
      );
      await onRefresh();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Error cambiando estado', 'error');
    } finally {
      setBusyId(null);
    }
  };

  const handleDestroy = async (inst: Instance) => {
    setBusyId(inst.id);
    try {
      await api.destroyInstance(inst.id);
      onNotify(`Instancia #${inst.id} destruida y oferta liberada`, 'success');
      if (logsInstance?.id === inst.id) {
        setLogsInstance(null);
      }
      await onRefresh();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Error destruyendo instancia', 'error');
    } finally {
      setBusyId(null);
    }
  };

  const handleSimulateMinute = async () => {
    setSimulatingTick(true);
    try {
      const res = await api.triggerBillingTick();
      onNotify(
        `Ciclo 60s aplicado: ${res.billed_instances} facturadas, $${res.total_charged.toFixed(5)} descontados`,
        'success'
      );
      await onRefresh();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Error al simular ciclo', 'error');
    } finally {
      setSimulatingTick(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-white tracking-tight">Mis Instancias</h2>
          <p className="text-sm text-slate-400 mt-1">
            Controlá el ciclo de vida de tus instancias, abrí su consola/logs con <code className="text-cyan-300">nvidia-smi</code> y monitoreá el consumo en vivo.
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          <button
            type="button"
            disabled={simulatingTick || runningInstances.length === 0}
            onClick={() => void handleSimulateMinute()}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-amber-500/15 hover:bg-amber-500/25 disabled:opacity-40 border border-amber-500/30 text-amber-300 text-sm font-medium transition-colors"
          >
            <Zap className="w-4 h-4" />
            {simulatingTick ? 'Facturando...' : 'Simular ciclo 60s'}
          </button>
          <button
            type="button"
            onClick={() => void onRefresh()}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 border border-slate-700 text-sm text-slate-200 transition-colors"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
            Actualizar
          </button>
        </div>
      </div>

      {/* Live Metrics Banner */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="bg-slate-900 border border-slate-800 rounded-2xl p-4">
          <p className="text-xs text-slate-400">Instancias Activas</p>
          <p className="text-2xl font-bold text-white mt-1 font-mono">
            {runningInstances.length}{' '}
            <span className="text-sm font-normal text-slate-500">/ {instances.length} total</span>
          </p>
        </div>
        <div className="bg-slate-900 border border-slate-800 rounded-2xl p-4">
          <p className="text-xs text-slate-400 flex items-center gap-1.5">
            <Activity className="w-3.5 h-3.5 text-amber-400" />
            Consumo Actual
          </p>
          <p className="text-2xl font-bold text-amber-300 mt-1 font-mono">
            ${totalRatePerHour.toFixed(4)}
            <span className="text-xs font-normal text-slate-400">/h</span>
          </p>
          <p className="text-[11px] text-slate-500 font-mono">
            -${(totalRatePerHour / 60).toFixed(5)} cada 60 segundos
          </p>
        </div>
        <div className="bg-slate-900 border border-slate-800 rounded-2xl p-4">
          <p className="text-xs text-slate-400">Créditos Disponibles</p>
          <p
            className={`text-2xl font-bold mt-1 font-mono ${
              user.credit <= 0 ? 'text-rose-400' : 'text-emerald-400'
            }`}
          >
            ${user.credit.toFixed(4)}
          </p>
          <p className="text-[11px] text-slate-500">Auto-detención automática al llegar a $0.00</p>
        </div>
      </div>

      {/* Instances List */}
      {instances.length === 0 ? (
        <div className="text-center py-16 bg-slate-900/50 border border-slate-800 rounded-2xl">
          <Server className="w-10 h-10 text-slate-600 mx-auto mb-3" />
          <p className="text-slate-300 font-medium">Aún no tenés instancias alquiladas</p>
          <p className="text-sm text-slate-500 mt-1">
            Andá al Marketplace para elegir una GPU y lanzar tu primera instancia.
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {instances.map((inst) => {
            const isRunning = inst.status === 'running';
            const lastBilledMs = inst.last_billed_at
              ? new Date(inst.last_billed_at).getTime()
              : tickNowMs;
            const elapsedSec = isRunning
              ? Math.max(0, Math.min(60, (tickNowMs - lastBilledMs) / 1000))
              : 0;
            const liveEstimatedCost =
              inst.total_cost + (isRunning ? (inst.dph_total / 3600) * elapsedSec : 0);

            return (
              <div
                key={inst.id}
                className="bg-slate-900/90 border border-slate-800 rounded-2xl p-5 space-y-4"
              >
                <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
                  <div className="space-y-1.5">
                    <div className="flex items-center gap-2.5 flex-wrap">
                      <span className="font-mono text-xs text-slate-400">#{inst.id}</span>
                      <h3 className="text-base font-bold text-white">
                        {inst.label || `${inst.num_gpus}x ${inst.gpu_name}`}
                      </h3>
                      <span
                        className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold border ${
                          isRunning
                            ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30'
                            : 'bg-amber-500/15 text-amber-300 border-amber-500/30'
                        }`}
                      >
                        <span
                          className={`w-1.5 h-1.5 rounded-full ${
                            isRunning ? 'bg-emerald-400 animate-pulse' : 'bg-amber-400'
                          }`}
                        />
                        {inst.status.toUpperCase()}
                      </span>
                    </div>

                    <div className="flex items-center gap-4 text-xs text-slate-400 flex-wrap">
                      <span className="text-indigo-300 font-medium">
                        {inst.num_gpus}x {inst.gpu_name} ({Math.round((inst.gpu_ram_mb * inst.num_gpus) / 1024)} GB VRAM)
                      </span>
                      <span>Plantilla: {inst.template_name}</span>
                      <span>Disco NVMe: {inst.disk_gb ?? inst.allocated_storage_gb} GB</span>
                      <span>{inst.geolocation}</span>
                    </div>
                  </div>

                  {/* Action Buttons */}
                  <div className="flex items-center gap-2.5 flex-wrap">
                    <button
                      type="button"
                      onClick={() => setLogsInstance(inst)}
                      className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-cyan-500/15 hover:bg-cyan-500/25 border border-cyan-500/30 text-cyan-300 text-xs font-semibold transition-colors"
                    >
                      <Terminal className="w-3.5 h-3.5" />
                      Terminal / Logs
                    </button>

                    {isRunning ? (
                      <button
                        type="button"
                        disabled={busyId === inst.id}
                        onClick={() => void handleToggleState(inst, 'stopped')}
                        className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-amber-500/15 hover:bg-amber-500/25 border border-amber-500/30 text-amber-300 text-xs font-semibold transition-colors"
                      >
                        <Square className="w-3.5 h-3.5" />
                        Detener
                      </button>
                    ) : (
                      <button
                        type="button"
                        disabled={busyId === inst.id}
                        onClick={() => void handleToggleState(inst, 'running')}
                        className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-emerald-500/15 hover:bg-emerald-500/25 border border-emerald-500/30 text-emerald-300 text-xs font-semibold transition-colors"
                      >
                        <Play className="w-3.5 h-3.5" />
                        Iniciar
                      </button>
                    )}

                    <button
                      type="button"
                      disabled={busyId === inst.id}
                      onClick={() => void handleDestroy(inst)}
                      className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-rose-500/15 hover:bg-rose-500/25 border border-rose-500/30 text-rose-300 text-xs font-semibold transition-colors"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                      Destruir
                    </button>
                  </div>
                </div>

                {inst.stopped_reason && !isRunning && (
                  <div className="flex items-center gap-2 px-3.5 py-2 rounded-xl bg-amber-500/10 border border-amber-500/30 text-amber-200 text-xs">
                    <AlertTriangle className="w-4 h-4 shrink-0 text-amber-400" />
                    <span>{inst.stopped_reason}</span>
                  </div>
                )}

                {/* Connection & Real-time Cost Grid */}
                <div className="grid grid-cols-1 md:grid-cols-3 gap-3 pt-2 border-t border-slate-800/80 text-xs">
                  <div className="bg-slate-950 rounded-xl p-3 border border-slate-800/80">
                    <p className="text-slate-500 flex items-center gap-1.5">
                      <Terminal className="w-3.5 h-3.5 text-cyan-400" />
                      Conexión SSH / Imagen
                    </p>
                    <p className="font-mono text-slate-200 mt-1 truncate">
                      ssh -p {inst.ssh_port} root@{inst.ssh_host}
                    </p>
                    <p className="font-mono text-[11px] text-slate-500 truncate mt-0.5">
                      {inst.docker_image}
                    </p>
                  </div>

                  <div className="bg-slate-950 rounded-xl p-3 border border-slate-800/80">
                    <p className="text-slate-500">Tarifa por Hora</p>
                    <p className="font-mono text-sm font-semibold text-white mt-1">
                      ${inst.dph_total.toFixed(4)}/h
                    </p>
                    <p className="font-mono text-[11px] text-slate-500 mt-0.5">
                      Cómputo ${inst.dph_base.toFixed(3)} + Disco ${inst.storage_dph.toFixed(4)}
                    </p>
                  </div>

                  <div className="bg-slate-950 rounded-xl p-3 border border-slate-800/80 flex items-center justify-between">
                    <div>
                      <p className="text-slate-500">Consumo Acumulado (Live)</p>
                      <p className="font-mono text-sm font-bold text-cyan-300 mt-1">
                        ${liveEstimatedCost.toFixed(5)}
                      </p>
                      <p className="text-[11px] text-slate-500 mt-0.5">
                        Facturado DB: ${inst.total_cost.toFixed(5)}
                      </p>
                    </div>
                    {inst.jupyter_url && isRunning && (
                      <a
                        href={inst.jupyter_url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-indigo-600/20 text-indigo-300 hover:bg-indigo-600/30 border border-indigo-500/30 font-medium"
                      >
                        Jupyter <ExternalLink className="w-3 h-3" />
                      </a>
                    )}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}

      <InstanceLogsModal instance={logsInstance} onClose={() => setLogsInstance(null)} />
    </div>
  );
}
