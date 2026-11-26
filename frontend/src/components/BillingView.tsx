import { useCallback, useEffect, useState } from 'react';
import { ArrowDownLeft, ArrowUpRight, CreditCard, DollarSign, RefreshCw, Zap } from 'lucide-react';
import { api } from '../api/client';
import type { BillingTransactionsResponse, User } from '../types/api';

interface BillingViewProps {
  user: User | null;
  onOpenAuth: () => void;
  onCreditsUpdated: () => Promise<void>;
  onNotify: (msg: string, type?: 'success' | 'error') => void;
}

export function BillingView({
  user,
  onOpenAuth,
  onCreditsUpdated,
  onNotify,
}: BillingViewProps) {
  const [billingData, setBillingData] = useState<BillingTransactionsResponse | null>(null);
  const [kindFilter, setKindFilter] = useState<string>('all');
  const [customAmount, setCustomAmount] = useState<string>('10');
  const [loading, setLoading] = useState(false);

  const loadTransactions = useCallback(async () => {
    if (!user) return;
    setLoading(true);
    try {
      const data = await api.getBillingTransactions(kindFilter, 100);
      setBillingData(data);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Error cargando transacciones', 'error');
    } finally {
      setLoading(false);
    }
  }, [user, kindFilter, onNotify]);

  useEffect(() => {
    void loadTransactions();
  }, [loadTransactions, user?.credit]);

  if (!user) {
    return (
      <div className="bg-slate-900/70 border border-slate-800 rounded-2xl p-12 text-center space-y-4">
        <CreditCard className="w-12 h-12 text-indigo-400 mx-auto" />
        <h2 className="text-xl font-bold text-white">Facturación y Créditos</h2>
        <p className="text-sm text-slate-400 max-w-md mx-auto">
          Iniciá sesión para recargar créditos virtuales, ver tu tasa de gasto por hora y auditar el historial de movimientos.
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

  const handleTopUp = async (amount: number) => {
    if (!Number.isFinite(amount) || amount <= 0) {
      onNotify('Ingresá un monto válido mayor a 0', 'error');
      return;
    }
    try {
      const res = await api.topUpCredits(amount);
      onNotify(
        `Recarga exitosa: +$${res.amount_added.toFixed(2)} USD (Saldo: $${res.credit.toFixed(2)})`,
        'success'
      );
      await onCreditsUpdated();
      await loadTransactions();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Error recargando créditos', 'error');
    }
  };

  const handleManualTick = async () => {
    try {
      const res = await api.triggerBillingTick();
      onNotify(
        `Simulador 60s ejecutado: ${res.billed_instances} instancias facturadas ($${res.total_charged.toFixed(5)})`,
        'success'
      );
      await onCreditsUpdated();
      await loadTransactions();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Error ejecutando ciclo', 'error');
    }
  };

  const spendRate = billingData?.spend_rate ?? user.spend_rate_per_hour;
  const currentCredit = billingData?.credit ?? user.credit;
  const totalSpend = billingData?.total_spend ?? user.total_spend;

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-white tracking-tight">Facturación y Créditos</h2>
          <p className="text-sm text-slate-400 mt-1">
            El facturador automático descuenta <code className="text-indigo-300">dph_total / 60</code> cada{' '}
            {billingData?.billing_interval_seconds ?? 60} segundos sobre instancias en estado{' '}
            <span className="text-emerald-300">running</span>.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => void handleManualTick()}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-amber-500/15 hover:bg-amber-500/25 border border-amber-500/30 text-amber-300 text-sm font-medium"
          >
            <Zap className="w-4 h-4" />
            Simular 1 min ahora
          </button>
          <button
            type="button"
            onClick={() => void loadTransactions()}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 border border-slate-700 text-sm text-slate-200"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
            Refrescar
          </button>
        </div>
      </div>

      {/* KPIs */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="bg-slate-900 border border-slate-800 rounded-2xl p-5">
          <p className="text-xs text-slate-400">Saldo Actual</p>
          <p
            className={`text-3xl font-bold mt-1 font-mono ${
              currentCredit <= 0 ? 'text-rose-400' : 'text-emerald-400'
            }`}
          >
            ${currentCredit.toFixed(4)}
          </p>
          <p className="text-[11px] text-slate-500 mt-1">Créditos disponibles en SQLite</p>
        </div>

        <div className="bg-slate-900 border border-slate-800 rounded-2xl p-5">
          <p className="text-xs text-slate-400">Gasto Estimado por Hora (spend_rate)</p>
          <p className="text-3xl font-bold text-amber-300 mt-1 font-mono">
            ${spendRate.toFixed(4)}
            <span className="text-sm font-normal text-slate-400">/h</span>
          </p>
          <p className="text-[11px] text-slate-500 font-mono mt-1">
            -${(spendRate / 60).toFixed(5)}/min · {billingData?.running_instances_count ?? 0} activas
          </p>
        </div>

        <div className="bg-slate-900 border border-slate-800 rounded-2xl p-5">
          <p className="text-xs text-slate-400">Gasto Histórico Total</p>
          <p className="text-3xl font-bold text-white mt-1 font-mono">${totalSpend.toFixed(4)}</p>
          <p className="text-[11px] text-slate-500 mt-1">Consumo acumulado de instancias</p>
        </div>
      </div>

      {/* Top Up Card */}
      <div className="bg-slate-900/90 border border-slate-800 rounded-2xl p-5 space-y-4">
        <h3 className="text-sm font-semibold text-white flex items-center gap-2">
          <DollarSign className="w-4 h-4 text-emerald-400" />
          Recarga Rápida de Créditos
        </h3>
        <div className="flex flex-wrap items-center gap-3">
          {[10, 25, 50].map((preset) => (
            <button
              key={preset}
              type="button"
              onClick={() => void handleTopUp(preset)}
              className="px-5 py-2.5 rounded-xl bg-slate-800 hover:bg-indigo-600 border border-slate-700 hover:border-indigo-500 text-sm font-mono font-semibold text-white transition-colors"
            >
              +${preset} USD
            </button>
          ))}
          <div className="flex items-center gap-2 ml-auto">
            <input
              type="number"
              min={1}
              step="0.5"
              value={customAmount}
              onChange={(e) => setCustomAmount(e.target.value)}
              className="w-28 px-3 py-2 rounded-xl bg-slate-950 border border-slate-800 text-sm font-mono text-white"
            />
            <button
              type="button"
              onClick={() => void handleTopUp(Number(customAmount))}
              className="px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-sm font-semibold transition-colors"
            >
              Recargar
            </button>
          </div>
        </div>
      </div>

      {/* Ledger */}
      <div className="bg-slate-900/90 border border-slate-800 rounded-2xl overflow-hidden">
        <div className="px-5 py-3.5 border-b border-slate-800 flex flex-wrap items-center justify-between gap-3">
          <h3 className="text-sm font-semibold text-white">
            Historial de Transacciones ({billingData?.total_transactions ?? 0})
          </h3>
          <div className="inline-flex rounded-xl bg-slate-950 border border-slate-800 p-0.5 text-xs">
            {[
              { id: 'all', label: 'Todos' },
              { id: 'topup', label: 'Recargas' },
              { id: 'usage_charge', label: 'Consumo' },
              { id: 'host_earning', label: 'Ganancias Host' },
            ].map((f) => (
              <button
                key={f.id}
                type="button"
                onClick={() => setKindFilter(f.id)}
                className={`px-3 py-1 rounded-lg font-medium transition-colors ${
                  kindFilter === f.id
                    ? 'bg-indigo-600 text-white'
                    : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                {f.label}
              </button>
            ))}
          </div>
        </div>

        {!billingData || billingData.transactions.length === 0 ? (
          <div className="p-8 text-center text-sm text-slate-500">
            Sin movimientos registrados para el filtro seleccionado.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-950/70 text-slate-400 uppercase tracking-wider">
                <tr>
                  <th className="px-5 py-3">Fecha</th>
                  <th className="px-5 py-3">Tipo</th>
                  <th className="px-5 py-3">Descripción</th>
                  <th className="px-5 py-3 text-right">Monto</th>
                  <th className="px-5 py-3 text-right">Saldo Posterior</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {billingData.transactions.map((tx) => {
                  const isPositive = tx.amount >= 0;
                  return (
                    <tr key={tx.id} className="hover:bg-slate-800/30">
                      <td className="px-5 py-3 font-mono text-slate-400 whitespace-nowrap">
                        {new Date(tx.created_at).toLocaleString()}
                      </td>
                      <td className="px-5 py-3">
                        <span
                          className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-md font-medium ${
                            isPositive
                              ? 'bg-emerald-500/15 text-emerald-300'
                              : 'bg-rose-500/15 text-rose-300'
                          }`}
                        >
                          {isPositive ? (
                            <ArrowDownLeft className="w-3 h-3" />
                          ) : (
                            <ArrowUpRight className="w-3 h-3" />
                          )}
                          {tx.kind}
                        </span>
                      </td>
                      <td className="px-5 py-3 text-slate-200">{tx.description}</td>
                      <td
                        className={`px-5 py-3 text-right font-mono font-semibold ${
                          isPositive ? 'text-emerald-400' : 'text-rose-400'
                        }`}
                      >
                        {isPositive ? '+' : ''}${tx.amount.toFixed(6)}
                      </td>
                      <td className="px-5 py-3 text-right font-mono text-slate-300">
                        ${tx.balance_after.toFixed(4)}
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
