import {
  Cpu,
  CreditCard,
  HardDrive,
  LogIn,
  LogOut,
  Server,
  Store,
  Zap,
} from 'lucide-react';
import type { NavTab, User } from '../types/api';

interface SidebarProps {
  activeTab: NavTab;
  onSelectTab: (tab: NavTab) => void;
  user: User | null;
  runningCount: number;
  onOpenAuth: () => void;
  onLogout: () => void;
}

export function Sidebar({
  activeTab,
  onSelectTab,
  user,
  runningCount,
  onOpenAuth,
  onLogout,
}: SidebarProps) {
  const navItems: { id: NavTab; label: string; icon: typeof Store; badge?: number }[] = [
    { id: 'marketplace', label: 'Marketplace', icon: Store },
    {
      id: 'instances',
      label: 'Mis Instancias',
      icon: Server,
      badge: runningCount > 0 ? runningCount : undefined,
    },
    { id: 'machines', label: 'Mis Máquinas (Host)', icon: HardDrive },
    { id: 'billing', label: 'Facturación/Créditos', icon: CreditCard },
  ];

  return (
    <aside className="w-64 shrink-0 bg-slate-900/95 border-r border-slate-800 flex flex-col justify-between min-h-screen sticky top-0 h-screen">
      <div>
        {/* Brand */}
        <div className="px-5 py-5 border-b border-slate-800 flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-indigo-500 to-cyan-500 flex items-center justify-center shadow-lg shadow-indigo-500/20">
            <Cpu className="w-5 h-5 text-white" />
          </div>
          <div>
            <h1 className="text-base font-bold tracking-tight text-white">ComputeGrid</h1>
            <p className="text-[11px] text-slate-400">Academic GPU Cloud</p>
          </div>
        </div>

        {/* Nav */}
        <nav className="p-3 space-y-1.5">
          {navItems.map((item) => {
            const Icon = item.icon;
            const isActive = activeTab === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => onSelectTab(item.id)}
                className={`w-full flex items-center justify-between px-3.5 py-2.5 rounded-xl text-sm font-medium transition-all ${
                  isActive
                    ? 'bg-indigo-600/20 text-indigo-300 border border-indigo-500/40 shadow-sm'
                    : 'text-slate-400 hover:text-slate-100 hover:bg-slate-800/70 border border-transparent'
                }`}
              >
                <span className="flex items-center gap-3">
                  <Icon className={`w-4 h-4 ${isActive ? 'text-indigo-400' : 'text-slate-400'}`} />
                  {item.label}
                </span>
                {item.badge !== undefined && (
                  <span className="px-2 py-0.5 text-xs font-semibold rounded-full bg-emerald-500/20 text-emerald-300 border border-emerald-500/30">
                    {item.badge}
                  </span>
                )}
              </button>
            );
          })}
        </nav>
      </div>

      {/* User & Credit Footer */}
      <div className="p-4 border-t border-slate-800 space-y-3 bg-slate-950/50">
        {user ? (
          <>
            <div className="rounded-xl bg-slate-900 border border-slate-800 p-3 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-xs text-slate-400">Saldo Disponible</span>
                <span
                  className={`text-sm font-bold font-mono ${
                    user.credit <= 0 ? 'text-rose-400' : 'text-emerald-400'
                  }`}
                >
                  ${user.credit.toFixed(4)}
                </span>
              </div>
              <div className="flex items-center justify-between text-xs">
                <span className="text-slate-500 flex items-center gap-1">
                  <Zap className="w-3 h-3 text-amber-400" />
                  Tasa activa
                </span>
                <span className="font-mono text-slate-300">
                  ${user.spend_rate_per_hour.toFixed(3)}/h
                </span>
              </div>
            </div>

            <div className="flex items-center justify-between px-1">
              <div className="min-w-0">
                <p className="text-sm font-medium text-slate-200 truncate">{user.username}</p>
                <p className="text-[11px] text-slate-500 truncate">{user.email}</p>
              </div>
              <button
                type="button"
                onClick={onLogout}
                title="Cerrar sesión"
                className="p-2 rounded-lg text-slate-400 hover:text-rose-400 hover:bg-slate-800 transition-colors"
              >
                <LogOut className="w-4 h-4" />
              </button>
            </div>
          </>
        ) : (
          <button
            type="button"
            onClick={onOpenAuth}
            className="w-full flex items-center justify-center gap-2 py-2.5 px-4 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-semibold transition-colors shadow-lg shadow-indigo-600/20"
          >
            <LogIn className="w-4 h-4" />
            Iniciar Sesión / Registro
          </button>
        )}
      </div>
    </aside>
  );
}
