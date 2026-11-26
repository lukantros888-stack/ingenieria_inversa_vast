import { useEffect, useState } from 'react';
import {
  ArrowUpDown,
  CheckCircle2,
  Cpu,
  Globe,
  HardDrive,
  RefreshCw,
  Rocket,
  ShieldCheck,
  Wifi,
} from 'lucide-react';
import { api } from '../api/client';
import type { Offer } from '../types/api';

interface MarketplaceViewProps {
  onSelectOffer: (offer: Offer) => void;
  refreshTrigger: number;
}

export function MarketplaceView({ onSelectOffer, refreshTrigger }: MarketplaceViewProps) {
  const [offers, setOffers] = useState<Offer[]>([]);
  const [gpuModels, setGpuModels] = useState<string[]>(['RTX 3090', 'RTX 4090', 'A100 80GB']);
  const [gpuFilter, setGpuFilter] = useState<string>('all');
  const [numGpusFilter, setNumGpusFilter] = useState<string>('all');
  const [sortBy, setSortBy] = useState<string>('price_asc');
  const [onlyVerified, setOnlyVerified] = useState<boolean>(false);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const fetchOffers = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.getOffers({
        gpuName: gpuFilter,
        numGpus: numGpusFilter === 'all' ? null : Number(numGpusFilter),
        onlyVerified,
        sortBy,
        allocatedStorage: 32,
      });
      setOffers(res.offers);
      if (res.gpu_models.length > 0) {
        setGpuModels(res.gpu_models);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Error al cargar ofertas');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void fetchOffers();
  }, [gpuFilter, numGpusFilter, sortBy, onlyVerified, refreshTrigger]);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-white tracking-tight">Marketplace de GPUs</h2>
          <p className="text-sm text-slate-400 mt-1">
            Explorá máquinas disponibles, filtrá por aceleradora o rig multi-GPU y lanzá contenedores al instante.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void fetchOffers()}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 border border-slate-700 text-sm text-slate-200 transition-colors self-start"
        >
          <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          Actualizar ({offers.length})
        </button>
      </div>

      {/* Filters Bar */}
      <div className="bg-slate-900/90 border border-slate-800 rounded-2xl p-4 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 items-end">
        <div>
          <label className="block text-xs font-medium text-slate-400 mb-1.5">Modelo de GPU</label>
          <select
            value={gpuFilter}
            onChange={(e) => setGpuFilter(e.target.value)}
            className="w-full px-3 py-2 rounded-xl bg-slate-950 border border-slate-800 text-sm text-white focus:outline-none focus:border-indigo-500"
          >
            <option value="all">Todas las GPUs</option>
            {gpuModels.map((model) => (
              <option key={model} value={model}>
                {model}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-400 mb-1.5">Cantidad de GPUs</label>
          <select
            value={numGpusFilter}
            onChange={(e) => setNumGpusFilter(e.target.value)}
            className="w-full px-3 py-2 rounded-xl bg-slate-950 border border-slate-800 text-sm text-white focus:outline-none focus:border-indigo-500"
          >
            <option value="all">Cualquier cantidad</option>
            <option value="1">1x GPU</option>
            <option value="2">2x GPUs</option>
            <option value="4">4x GPUs</option>
            <option value="6">6x GPUs</option>
            <option value="8">8x GPUs</option>
          </select>
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-400 mb-1.5 flex items-center gap-1.5">
            <ArrowUpDown className="w-3.5 h-3.5" />
            Ordenar por
          </label>
          <select
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value)}
            className="w-full px-3 py-2 rounded-xl bg-slate-950 border border-slate-800 text-sm text-white focus:outline-none focus:border-indigo-500"
          >
            <option value="price_asc">Precio/hora total (Menor a Mayor)</option>
            <option value="price_desc">Precio/hora total (Mayor a Menor)</option>
            <option value="price_per_gpu_asc">Precio por GPU (Menor a Mayor)</option>
            <option value="reliability_desc">Mayor Fiabilidad</option>
            <option value="vram_desc">Mayor VRAM Total</option>
            <option value="score_desc">Mejor Puntaje Calidad/Precio</option>
          </select>
        </div>

        <label className="flex items-center gap-2.5 px-3 py-2.5 rounded-xl bg-slate-950 border border-slate-800 cursor-pointer hover:border-slate-700">
          <input
            type="checkbox"
            checked={onlyVerified}
            onChange={(e) => setOnlyVerified(e.target.checked)}
            className="rounded border-slate-700 bg-slate-900 text-indigo-500 focus:ring-indigo-500"
          />
          <span className="text-sm text-slate-300 flex items-center gap-1.5">
            <ShieldCheck className="w-4 h-4 text-emerald-400" />
            Solo hosts verificados
          </span>
        </label>
      </div>

      {error && (
        <div className="p-4 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-300 text-sm">
          {error}
        </div>
      )}

      {/* Offers Grid */}
      {loading && offers.length === 0 ? (
        <div className="grid grid-cols-1 gap-4">
          {[1, 2, 3].map((i) => (
            <div
              key={i}
              className="h-32 rounded-2xl bg-slate-900/60 border border-slate-800 animate-pulse"
            />
          ))}
        </div>
      ) : offers.length === 0 ? (
        <div className="text-center py-16 bg-slate-900/50 border border-slate-800 rounded-2xl">
          <Cpu className="w-10 h-10 text-slate-600 mx-auto mb-3" />
          <p className="text-slate-300 font-medium">No hay ofertas disponibles con esos filtros</p>
          <p className="text-sm text-slate-500 mt-1">
            Probá quitando alguno de los filtros o publicá una máquina en la pestaña Host.
          </p>
        </div>
      ) : (
        <div className="space-y-3">
          {offers.map((offer) => {
            const totalVramGb = Math.round(offer.gpu_total_ram_mb / 1024);
            const perGpuVramGb = Math.round(offer.gpu_ram_mb / 1024);
            const cpuRamGb = Math.round(offer.cpu_ram_mb / 1024);
            const reliabilityPct = (offer.reliability * 100).toFixed(1);

            return (
              <div
                key={offer.id}
                className="bg-slate-900/90 hover:bg-slate-900 border border-slate-800 hover:border-indigo-500/40 rounded-2xl p-5 transition-all flex flex-col lg:flex-row lg:items-center justify-between gap-5"
              >
                {/* Left: GPU & Host */}
                <div className="space-y-2 min-w-[240px]">
                  <div className="flex items-center gap-2.5 flex-wrap">
                    <span className="px-2.5 py-1 rounded-lg bg-indigo-500/15 border border-indigo-500/30 text-indigo-300 text-xs font-bold">
                      {offer.num_gpus}x {offer.gpu_name}
                    </span>
                    <span className="text-sm font-semibold text-white">
                      {totalVramGb} GB VRAM
                      {offer.num_gpus > 1 ? ` (${perGpuVramGb} GB c/u)` : ''}
                    </span>
                    {offer.verified && (
                      <span
                        title="Host verificado"
                        className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-emerald-500/15 text-emerald-300 text-[11px] font-medium border border-emerald-500/30"
                      >
                        <CheckCircle2 className="w-3 h-3" />
                        Verificado
                      </span>
                    )}
                  </div>

                  <div className="flex items-center gap-4 text-xs text-slate-400 flex-wrap">
                    <span className="font-mono text-slate-300">{offer.hostname}</span>
                    <span className="flex items-center gap-1">
                      <Globe className="w-3.5 h-3.5 text-slate-500" />
                      {offer.geolocation}
                    </span>
                    <span>CUDA {offer.cuda_version.toFixed(1)}</span>
                  </div>
                </div>

                {/* Middle: Specs */}
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 flex-1 text-xs">
                  <div>
                    <p className="text-slate-500">CPU / RAM</p>
                    <p className="text-slate-200 font-medium mt-0.5 truncate" title={offer.cpu_name}>
                      {offer.cpu_cores} vCPU · {cpuRamGb} GB
                    </p>
                  </div>
                  <div>
                    <p className="text-slate-500 flex items-center gap-1">
                      <HardDrive className="w-3 h-3" /> Disco Máx.
                    </p>
                    <p className="text-slate-200 font-medium mt-0.5">
                      {offer.disk_space_gb.toFixed(0)} GB NVMe
                    </p>
                  </div>
                  <div>
                    <p className="text-slate-500 flex items-center gap-1">
                      <Wifi className="w-3 h-3" /> Red Up/Down
                    </p>
                    <p className="text-slate-200 font-medium mt-0.5 font-mono">
                      {offer.inet_up_mbps.toFixed(0)} / {offer.inet_down_mbps.toFixed(0)} Mbps
                    </p>
                  </div>
                  <div>
                    <p className="text-slate-500">Fiabilidad</p>
                    <p
                      className={`font-semibold mt-0.5 ${
                        offer.reliability >= 0.98 ? 'text-emerald-400' : 'text-amber-400'
                      }`}
                    >
                      {reliabilityPct}%
                    </p>
                  </div>
                </div>

                {/* Right: Price & Action */}
                <div className="flex items-center justify-between lg:justify-end gap-5 pt-3 lg:pt-0 border-t lg:border-t-0 border-slate-800">
                  <div className="text-left lg:text-right">
                    <div className="text-xl font-bold text-white font-mono">
                      ${offer.dph_total.toFixed(4)}
                      <span className="text-xs font-normal text-slate-400">/h</span>
                    </div>
                    <div className="text-[11px] text-slate-400 font-mono">
                      ${offer.dph_per_gpu.toFixed(4)}/GPU · base ${offer.dph_base.toFixed(2)}
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => onSelectOffer(offer)}
                    className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-semibold transition-colors shadow-lg shadow-indigo-600/20"
                  >
                    <Rocket className="w-4 h-4" />
                    Alquilar
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
