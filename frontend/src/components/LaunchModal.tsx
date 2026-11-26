import { useEffect, useState } from 'react';
import { Box, HardDrive, Rocket, Tag, X } from 'lucide-react';
import { api } from '../api/client';
import type { Instance, Offer, Template, User } from '../types/api';

interface LaunchModalProps {
  offer: Offer | null;
  templates: Template[];
  user: User | null;
  onClose: () => void;
  onRequireAuth: () => void;
  onLaunched: (instance: Instance) => void;
}

export function LaunchModal({
  offer,
  templates,
  user,
  onClose,
  onRequireAuth,
  onLaunched,
}: LaunchModalProps) {
  const [selectedTemplateId, setSelectedTemplateId] = useState<number>(0);
  const [storageGb, setStorageGb] = useState<number>(32);
  const [label, setLabel] = useState<string>('');
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (offer && templates.length > 0) {
      const firstTpl = templates[0];
      setSelectedTemplateId(firstTpl.id);
      setStorageGb(Math.min(firstTpl.default_disk_gb, offer.disk_space_gb));
      setLabel(`${offer.num_gpus}x-${offer.gpu_name.toLowerCase().replace(/\s+/g, '-')}`);
      setError(null);
    }
  }, [offer, templates]);

  if (!offer) return null;

  const maxDiskGb = Math.max(16, Math.min(1000, Math.floor(offer.disk_space_gb)));
  const selectedTemplate = templates.find((t) => t.id === selectedTemplateId) || templates[0];
  const storageDph = (storageGb * offer.storage_cost_gb_month) / 730.0;
  const estimatedDphTotal = offer.dph_base + storageDph;
  const costPerMinute = estimatedDphTotal / 60.0;
  const estimatedHours = user && estimatedDphTotal > 0 ? user.credit / estimatedDphTotal : 0;

  const handleTemplateSelect = (tpl: Template) => {
    setSelectedTemplateId(tpl.id);
    setStorageGb(Math.max(16, Math.min(tpl.default_disk_gb, maxDiskGb)));
  };

  const handleStorageInput = (raw: number) => {
    if (!Number.isFinite(raw)) return;
    setStorageGb(Math.max(16, Math.min(maxDiskGb, Math.round(raw))));
  };

  const handleLaunch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!user) {
      onRequireAuth();
      return;
    }
    if (!selectedTemplate) return;

    setLoading(true);
    setError(null);
    try {
      const instance = await api.createInstance({
        offer_id: offer.id,
        template_id: selectedTemplate.id,
        disk_gb: storageGb,
        label: label.trim() || undefined,
      });
      onLaunched(instance);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No se pudo lanzar la instancia');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-slate-950/80 backdrop-blur-sm flex items-center justify-center p-4 overflow-y-auto">
      <div className="bg-slate-900 border border-slate-800 rounded-2xl w-full max-w-3xl shadow-2xl overflow-hidden my-8">
        <div className="px-6 py-4 border-b border-slate-800 flex items-center justify-between">
          <div>
            <h2 className="text-lg font-bold text-white flex items-center gap-2">
              <Rocket className="w-5 h-5 text-indigo-400" />
              Configurar y Lanzar Instancia GPU
            </h2>
            <p className="text-xs text-slate-400 mt-0.5">
              {offer.num_gpus}x {offer.gpu_name} · {Math.round(offer.gpu_total_ram_mb / 1024)} GB VRAM ·{' '}
              {offer.hostname} ({offer.geolocation})
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <form onSubmit={handleLaunch} className="p-6 space-y-6">
          {error && (
            <div className="p-3 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-300 text-sm">
              {error}
            </div>
          )}

          {/* Template Picker */}
          <div className="space-y-2.5">
            <label className="block text-xs font-semibold uppercase tracking-wider text-slate-400">
              1. Elegir Plantilla Docker ({templates.length} disponibles)
            </label>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              {templates.map((tpl) => {
                const selected = tpl.id === selectedTemplateId;
                return (
                  <button
                    key={tpl.id}
                    type="button"
                    onClick={() => handleTemplateSelect(tpl)}
                    className={`text-left p-3.5 rounded-xl border transition-all flex flex-col justify-between ${
                      selected
                        ? 'bg-indigo-600/15 border-indigo-500 shadow-sm shadow-indigo-500/10'
                        : 'bg-slate-950 border-slate-800 hover:border-slate-700'
                    }`}
                  >
                    <div>
                      <div className="flex items-center justify-between gap-2">
                        <div className="flex items-center gap-2 min-w-0">
                          <Box
                            className={`w-4 h-4 shrink-0 ${
                              selected ? 'text-indigo-400' : 'text-slate-400'
                            }`}
                          />
                          <span className="font-semibold text-sm text-white truncate">
                            {tpl.name}
                          </span>
                        </div>
                        <span className="text-[10px] px-2 py-0.5 rounded-md bg-slate-800 text-slate-300 font-mono shrink-0">
                          {tpl.runtype.toUpperCase()}
                        </span>
                      </div>
                      <p className="text-xs text-slate-400 mt-1.5 line-clamp-2">
                        {tpl.description}
                      </p>
                    </div>
                    <div className="mt-2 pt-2 border-t border-slate-800/70 flex items-center justify-between gap-2 text-[11px]">
                      <span className="font-mono text-cyan-400 truncate">
                        {tpl.docker_image}:{tpl.tag}
                      </span>
                      <span className="text-slate-500 shrink-0 font-mono">
                        {tpl.default_disk_gb} GB rec.
                      </span>
                    </div>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Storage Slider & Label */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div className="space-y-2 bg-slate-950/70 border border-slate-800 rounded-xl p-3.5">
              <label className="text-xs font-semibold uppercase tracking-wider text-slate-400 flex items-center justify-between">
                <span className="flex items-center gap-1.5">
                  <HardDrive className="w-3.5 h-3.5 text-indigo-400" />
                  2. Almacenamiento NVMe
                </span>
                <div className="flex items-center gap-1.5">
                  <input
                    type="number"
                    min={16}
                    max={maxDiskGb}
                    value={storageGb}
                    onChange={(e) => handleStorageInput(Number(e.target.value))}
                    className="w-20 px-2 py-0.5 rounded-lg bg-slate-900 border border-slate-700 text-right font-mono text-xs text-indigo-300 focus:outline-none focus:border-indigo-500"
                  />
                  <span className="font-mono text-xs text-slate-400">GB</span>
                </div>
              </label>
              <input
                type="range"
                min={16}
                max={maxDiskGb}
                step={8}
                value={storageGb}
                onChange={(e) => setStorageGb(Number(e.target.value))}
                className="w-full accent-indigo-500 cursor-pointer"
              />
              <div className="flex justify-between text-[11px] text-slate-500 font-mono">
                <span>16 GB</span>
                <span>Disco libre nodo: {offer.disk_space_gb.toFixed(0)} GB</span>
              </div>
            </div>

            <div className="space-y-2 bg-slate-950/70 border border-slate-800 rounded-xl p-3.5">
              <label className="text-xs font-semibold uppercase tracking-wider text-slate-400 flex items-center gap-1.5">
                <Tag className="w-3.5 h-3.5 text-cyan-400" />
                3. Etiqueta de Instancia
              </label>
              <input
                type="text"
                value={label}
                onChange={(e) => setLabel(e.target.value)}
                placeholder="ej. entrenamiento-llm"
                className="w-full px-3.5 py-2 rounded-xl bg-slate-900 border border-slate-800 text-sm text-white focus:outline-none focus:border-indigo-500"
              />
              <p className="text-[11px] text-slate-500">
                Identificador visible en tu panel de Mis Instancias.
              </p>
            </div>
          </div>

          {/* Cost Breakdown */}
          <div className="rounded-xl bg-slate-950 border border-slate-800 p-4 space-y-2 text-sm">
            <div className="flex justify-between text-slate-400">
              <span>Tarifa base GPUs ({offer.num_gpus}x {offer.gpu_name})</span>
              <span className="font-mono text-slate-200">${offer.dph_base.toFixed(4)}/h</span>
            </div>
            <div className="flex justify-between text-slate-400">
              <span>
                Almacenamiento NVMe extra ({storageGb} GB @ ${offer.storage_cost_gb_month.toFixed(2)}/GB·mes)
              </span>
              <span className="font-mono text-cyan-300">+${storageDph.toFixed(5)}/h</span>
            </div>
            <div className="border-t border-slate-800 pt-2.5 flex justify-between items-center font-semibold text-white">
              <span>Precio Final por Hora</span>
              <div className="text-right font-mono">
                <span className="text-xl text-emerald-400">${estimatedDphTotal.toFixed(4)}/h</span>
                <span className="block text-[11px] text-slate-400 font-normal">
                  ${costPerMinute.toFixed(5)} por ciclo de 60s
                </span>
              </div>
            </div>
            {user && (
              <div className="text-xs text-slate-400 pt-1 flex justify-between border-t border-slate-900">
                <span>Autonomía estimada con tu saldo (${user.credit.toFixed(2)})</span>
                <span className="font-mono text-cyan-300">~{estimatedHours.toFixed(1)} horas</span>
              </div>
            )}
          </div>

          <div className="flex items-center justify-end gap-3 pt-1">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-300 text-sm font-medium transition-colors"
            >
              Cancelar
            </button>
            <button
              type="submit"
              disabled={loading}
              className="inline-flex items-center gap-2 px-6 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white text-sm font-semibold transition-colors shadow-lg shadow-indigo-600/20"
            >
              <Rocket className="w-4 h-4" />
              {loading
                ? 'Aprovisionando...'
                : user
                ? 'Confirmar y Lanzar'
                : 'Iniciar Sesión para Alquilar'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
