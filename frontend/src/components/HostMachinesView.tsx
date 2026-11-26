import { useEffect, useState } from 'react';
import {
  DollarSign,
  HardDrive,
  Pause,
  Play,
  PlusCircle,
  RefreshCw,
  Server,
  Trash2,
} from 'lucide-react';
import { api } from '../api/client';
import type { Machine, User } from '../types/api';

interface HostMachinesViewProps {
  user: User | null;
  onOpenAuth: () => void;
  onMachineChanged: () => Promise<void>;
  onNotify: (msg: string, type?: 'success' | 'error') => void;
}

export function HostMachinesView({
  user,
  onOpenAuth,
  onMachineChanged,
  onNotify,
}: HostMachinesViewProps) {
  const [machines, setMachines] = useState<Machine[]>([]);
  const [loading, setLoading] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  const [hostname, setHostname] = useState('host-node-01');
  const [gpuName, setGpuName] = useState('RTX 3090');
  const [numGpus, setNumGpus] = useState(2);
  const [vramGb, setVramGb] = useState(24);
  const [cpuCores, setCpuCores] = useState(32);
  const [ramGb, setRamGb] = useState(128);
  const [diskGb, setDiskGb] = useState(1000);
  const [netSpeedMbps, setNetSpeedMbps] = useState(2000);
  const [geolocation, setGeolocation] = useState('AR-BuenosAires');
  const [dphBase, setDphBase] = useState(0.42);

  const loadMachines = async () => {
    if (!user) return;
    setLoading(true);
    try {
      const list = await api.getMachines();
      setMachines(list);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Error al cargar máquinas', 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadMachines();
  }, [user?.id]);

  if (!user) {
    return (
      <div className="bg-slate-900/70 border border-slate-800 rounded-2xl p-12 text-center space-y-4">
        <HardDrive className="w-12 h-12 text-indigo-400 mx-auto" />
        <h2 className="text-xl font-bold text-white">Portal de Proveedores (Host)</h2>
        <p className="text-sm text-slate-400 max-w-md mx-auto">
          Iniciá sesión para publicar tus servidores GPU en el Marketplace de ComputeGrid, controlar su estado y revisar tus ganancias.
        </p>
        <button
          type="button"
          onClick={onOpenAuth}
          className="px-6 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-semibold"
        >
          Iniciar Sesión
        </button>
      </div>
    );
  }

  const totalEarnings = machines.reduce((acc, m) => acc + (m.total_earnings || 0), 0);
  const rentedCount = machines.filter((m) => m.rented).length;

  const handlePublish = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      await api.publishMachine({
        hostname,
        gpu_name: gpuName,
        num_gpus: numGpus,
        gpu_ram_mb: Math.round(vramGb * 1024),
        cpu_name: 'AMD EPYC 7543P',
        cpu_cores: cpuCores,
        cpu_ram_mb: Math.round(ramGb * 1024),
        disk_space_gb: diskGb,
        inet_up_mbps: netSpeedMbps,
        inet_down_mbps: netSpeedMbps,
        geolocation,
        cuda_version: 12.4,
        reliability: 0.99,
        verified: true,
        dph_base: dphBase,
        storage_cost_gb_month: 0.15,
      });
      onNotify(`Nodo ${hostname} publicado en el Marketplace`, 'success');
      await loadMachines();
      await onMachineChanged();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'No se pudo publicar la máquina', 'error');
    } finally {
      setSubmitting(false);
    }
  };

  const handleToggleRentable = async (m: Machine) => {
    try {
      await api.updateMachine(m.id, { rentable: !m.rentable });
      onNotify(
        m.rentable ? `Oferta de ${m.hostname} pausada` : `Oferta de ${m.hostname} activada`,
        'success'
      );
      await loadMachines();
      await onMachineChanged();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Error actualizando máquina', 'error');
    }
  };

  const handleDelete = async (m: Machine) => {
    try {
      await api.deleteMachine(m.id);
      onNotify(`Máquina ${m.hostname} eliminada`, 'success');
      await loadMachines();
      await onMachineChanged();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'No se pudo eliminar', 'error');
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-white tracking-tight">Mis Máquinas (Host)</h2>
          <p className="text-sm text-slate-400 mt-1">
            Publicá nodos GPU propios en el Marketplace, administrá su disponibilidad y monitoreá tus ingresos generados.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void loadMachines()}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 border border-slate-700 text-sm text-slate-200 self-start"
        >
          <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          Actualizar
        </button>
      </div>

      {/* Host KPIs */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="bg-slate-900 border border-slate-800 rounded-2xl p-4">
          <p className="text-xs text-slate-400">Nodos Publicados</p>
          <p className="text-2xl font-bold text-white mt-1 font-mono">{machines.length}</p>
        </div>
        <div className="bg-slate-900 border border-slate-800 rounded-2xl p-4">
          <p className="text-xs text-slate-400">Nodos Alquilados</p>
          <p className="text-2xl font-bold text-cyan-300 mt-1 font-mono">
            {rentedCount}{' '}
            <span className="text-xs font-normal text-slate-500">/ {machines.length}</span>
          </p>
        </div>
        <div className="bg-slate-900 border border-slate-800 rounded-2xl p-4">
          <p className="text-xs text-slate-400 flex items-center gap-1">
            <DollarSign className="w-3.5 h-3.5 text-emerald-400" />
            Ganancias Acumuladas
          </p>
          <p className="text-2xl font-bold text-emerald-400 mt-1 font-mono">
            ${totalEarnings.toFixed(4)}
          </p>
        </div>
      </div>

      {/* Publish Form */}
      <form
        onSubmit={handlePublish}
        className="bg-slate-900/90 border border-slate-800 rounded-2xl p-5 space-y-4"
      >
        <h3 className="text-sm font-semibold text-white flex items-center gap-2">
          <PlusCircle className="w-4 h-4 text-indigo-400" />
          Publicar Nuevo Nodo GPU en el Marketplace
        </h3>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
          <div>
            <label className="block text-xs text-slate-400 mb-1">Nombre / Hostname</label>
            <input
              type="text"
              required
              value={hostname}
              onChange={(e) => setHostname(e.target.value)}
              className="w-full px-3 py-2 rounded-xl bg-slate-950 border border-slate-800 text-sm text-white"
            />
          </div>

          <div>
            <label className="block text-xs text-slate-400 mb-1">Modelo GPU</label>
            <select
              value={gpuName}
              onChange={(e) => {
                const val = e.target.value;
                setGpuName(val);
                setVramGb(val === 'A100 80GB' ? 80 : 24);
              }}
              className="w-full px-3 py-2 rounded-xl bg-slate-950 border border-slate-800 text-sm text-white"
            >
              <option value="RTX 3090">RTX 3090</option>
              <option value="RTX 4090">RTX 4090</option>
              <option value="A100 80GB">A100 80GB</option>
            </select>
          </div>

          <div>
            <label className="block text-xs text-slate-400 mb-1">Cantidad GPUs</label>
            <input
              type="number"
              min={1}
              max={16}
              required
              value={numGpus}
              onChange={(e) => setNumGpus(Number(e.target.value))}
              className="w-full px-3 py-2 rounded-xl bg-slate-950 border border-slate-800 text-sm text-white font-mono"
            />
          </div>

          <div>
            <label className="block text-xs text-slate-400 mb-1">VRAM / GPU (GB)</label>
            <input
              type="number"
              min={4}
              max={256}
              required
              value={vramGb}
              onChange={(e) => setVramGb(Number(e.target.value))}
              className="w-full px-3 py-2 rounded-xl bg-slate-950 border border-slate-800 text-sm text-white font-mono"
            />
          </div>

          <div>
            <label className="block text-xs text-slate-400 mb-1">vCPU (Núcleos)</label>
            <input
              type="number"
              min={2}
              max={512}
              required
              value={cpuCores}
              onChange={(e) => setCpuCores(Number(e.target.value))}
              className="w-full px-3 py-2 rounded-xl bg-slate-950 border border-slate-800 text-sm text-white font-mono"
            />
          </div>

          <div>
            <label className="block text-xs text-slate-400 mb-1">RAM Sistema (GB)</label>
            <input
              type="number"
              min={8}
              max={4096}
              required
              value={ramGb}
              onChange={(e) => setRamGb(Number(e.target.value))}
              className="w-full px-3 py-2 rounded-xl bg-slate-950 border border-slate-800 text-sm text-white font-mono"
            />
          </div>

          <div>
            <label className="block text-xs text-slate-400 mb-1">Disco NVMe (GB)</label>
            <input
              type="number"
              min={50}
              required
              value={diskGb}
              onChange={(e) => setDiskGb(Number(e.target.value))}
              className="w-full px-3 py-2 rounded-xl bg-slate-950 border border-slate-800 text-sm text-white font-mono"
            />
          </div>

          <div>
            <label className="block text-xs text-slate-400 mb-1">Red Up/Down (Mbps)</label>
            <input
              type="number"
              min={50}
              required
              value={netSpeedMbps}
              onChange={(e) => setNetSpeedMbps(Number(e.target.value))}
              className="w-full px-3 py-2 rounded-xl bg-slate-950 border border-slate-800 text-sm text-white font-mono"
            />
          </div>

          <div>
            <label className="block text-xs text-slate-400 mb-1">Región</label>
            <input
              type="text"
              required
              value={geolocation}
              onChange={(e) => setGeolocation(e.target.value)}
              className="w-full px-3 py-2 rounded-xl bg-slate-950 border border-slate-800 text-sm text-white"
            />
          </div>

          <div>
            <label className="block text-xs text-slate-400 mb-1">Precio Base ($/h)</label>
            <input
              type="number"
              step="0.01"
              min={0.02}
              required
              value={dphBase}
              onChange={(e) => setDphBase(Number(e.target.value))}
              className="w-full px-3 py-2 rounded-xl bg-slate-950 border border-slate-800 text-sm text-white font-mono"
            />
          </div>
        </div>

        <div className="flex justify-end pt-1">
          <button
            type="submit"
            disabled={submitting}
            className="inline-flex items-center gap-2 py-2.5 px-5 rounded-xl bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white text-sm font-semibold transition-colors shadow-lg shadow-indigo-600/20"
          >
            <PlusCircle className="w-4 h-4" />
            {submitting ? 'Publicando...' : 'Publicar Nodo en Marketplace'}
          </button>
        </div>
      </form>

      {/* Host Machines Table */}
      <div className="bg-slate-900/90 border border-slate-800 rounded-2xl overflow-hidden">
        <div className="px-5 py-3.5 border-b border-slate-800 flex items-center justify-between">
          <h3 className="text-sm font-semibold text-white">
            Máquinas Propias Publicadas ({machines.length})
          </h3>
        </div>

        {machines.length === 0 ? (
          <div className="text-center py-12">
            <Server className="w-9 h-9 text-slate-600 mx-auto mb-2" />
            <p className="text-sm text-slate-400">No tenés máquinas registradas en tu cuenta.</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-950/70 text-slate-400 uppercase tracking-wider">
                <tr>
                  <th className="px-5 py-3">Nodo / Región</th>
                  <th className="px-5 py-3">Hardware</th>
                  <th className="px-5 py-3 text-right">Precio Base</th>
                  <th className="px-5 py-3">Estado</th>
                  <th className="px-5 py-3 text-right">Ganancias</th>
                  <th className="px-5 py-3 text-right">Acciones</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {machines.map((m) => {
                  const totalVramGb = Math.round((m.gpu_ram_mb * m.num_gpus) / 1024);
                  const sysRamGb = Math.round(m.cpu_ram_mb / 1024);

                  return (
                    <tr key={m.id} className="hover:bg-slate-800/30">
                      <td className="px-5 py-3.5">
                        <p className="font-mono font-semibold text-white">{m.hostname}</p>
                        <p className="text-slate-400 mt-0.5">{m.geolocation}</p>
                      </td>
                      <td className="px-5 py-3.5">
                        <div className="flex items-center gap-2 flex-wrap">
                          <span className="px-2 py-0.5 rounded-md bg-indigo-500/15 text-indigo-300 font-semibold">
                            {m.num_gpus}x {m.gpu_name} ({totalVramGb} GB)
                          </span>
                        </div>
                        <p className="text-slate-400 mt-1 font-mono">
                          {m.cpu_cores} vCPU · {sysRamGb} GB RAM · {m.disk_space_gb} GB NVMe · {m.inet_up_mbps} Mbps
                        </p>
                      </td>
                      <td className="px-5 py-3.5 text-right font-mono text-white font-semibold">
                        ${(m.dph_base ?? 0).toFixed(4)}/h
                      </td>
                      <td className="px-5 py-3.5">
                        {m.rented ? (
                          <span className="px-2.5 py-0.5 rounded-full bg-cyan-500/15 text-cyan-300 border border-cyan-500/30 font-medium">
                            Alquilada
                          </span>
                        ) : m.rentable ? (
                          <span className="px-2.5 py-0.5 rounded-full bg-emerald-500/15 text-emerald-300 border border-emerald-500/30 font-medium">
                            Disponible
                          </span>
                        ) : (
                          <span className="px-2.5 py-0.5 rounded-full bg-slate-700/50 text-slate-300 font-medium">
                            Pausada
                          </span>
                        )}
                      </td>
                      <td className="px-5 py-3.5 text-right font-mono font-bold text-emerald-400">
                        ${(m.total_earnings ?? 0).toFixed(4)}
                      </td>
                      <td className="px-5 py-3.5 text-right">
                        {m.rented ? (
                          <span className="text-slate-500 italic">En uso</span>
                        ) : (
                          <div className="inline-flex items-center gap-2">
                            <button
                              type="button"
                              onClick={() => void handleToggleRentable(m)}
                              className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700"
                            >
                              {m.rentable ? (
                                <>
                                  <Pause className="w-3 h-3 text-amber-400" /> Pausar
                                </>
                              ) : (
                                <>
                                  <Play className="w-3 h-3 text-emerald-400" /> Activar
                                </>
                              )}
                            </button>
                            <button
                              type="button"
                              onClick={() => void handleDelete(m)}
                              className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-rose-500/10 hover:bg-rose-500/20 text-rose-300 border border-rose-500/30"
                            >
                              <Trash2 className="w-3 h-3" /> Eliminar
                            </button>
                          </div>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
