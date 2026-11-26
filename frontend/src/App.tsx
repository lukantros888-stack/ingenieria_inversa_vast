import { useCallback, useEffect, useState } from 'react';
import { CheckCircle2, XCircle } from 'lucide-react';
import { api, getStoredToken, setStoredToken } from './api/client';
import { AuthModal } from './components/AuthModal';
import { BillingView } from './components/BillingView';
import { HostMachinesView } from './components/HostMachinesView';
import { InstancesView } from './components/InstancesView';
import { LaunchModal } from './components/LaunchModal';
import { MarketplaceView } from './components/MarketplaceView';
import { Sidebar } from './components/Sidebar';
import type { AuthResponse, Instance, NavTab, Offer, Template, User } from './types/api';

interface ToastState {
  message: string;
  type: 'success' | 'error';
}

export function App() {
  const [activeTab, setActiveTab] = useState<NavTab>('marketplace');
  const [user, setUser] = useState<User | null>(null);
  const [templates, setTemplates] = useState<Template[]>([]);
  const [instances, setInstances] = useState<Instance[]>([]);
  const [loadingInstances, setLoadingInstances] = useState(false);

  const [selectedOffer, setSelectedOffer] = useState<Offer | null>(null);
  const [authModalOpen, setAuthModalOpen] = useState(false);
  const [offersRefreshKey, setOffersRefreshKey] = useState(0);
  const [toast, setToast] = useState<ToastState | null>(null);

  const showToast = useCallback((message: string, type: 'success' | 'error' = 'success') => {
    setToast({ message, type });
    setTimeout(() => {
      setToast((prev) => (prev?.message === message ? null : prev));
    }, 4500);
  }, []);

  const refreshUserAndInstances = useCallback(async () => {
    if (!getStoredToken()) {
      setUser(null);
      setInstances([]);
      return;
    }
    try {
      const [me, myInstances] = await Promise.all([api.getMe(), api.getInstances()]);
      setUser(me);
      setInstances(myInstances);
    } catch {
      setUser(null);
      setInstances([]);
    }
  }, []);

  // Carga inicial: plantillas + usuario si existe token
  useEffect(() => {
    void api
      .getTemplates()
      .then(setTemplates)
      .catch(() => {
        showToast('No se pudieron cargar las plantillas Docker', 'error');
      });

    if (getStoredToken()) {
      setLoadingInstances(true);
      void refreshUserAndInstances().finally(() => setLoadingInstances(false));
    }
  }, [refreshUserAndInstances, showToast]);

  // Polling cada 5s para ver en vivo descuentos del facturador en segundo plano
  useEffect(() => {
    if (!user) return;
    const interval = setInterval(() => {
      void refreshUserAndInstances();
    }, 5000);
    return () => clearInterval(interval);
  }, [user, refreshUserAndInstances]);

  const handleAuthSuccess = (auth: AuthResponse) => {
    setStoredToken(auth.access_token);
    setUser(auth.user);
    void refreshUserAndInstances();
    showToast(`Bienvenido, ${auth.user.username}`, 'success');
  };

  const handleLogout = () => {
    setStoredToken(null);
    setUser(null);
    setInstances([]);
    showToast('Sesión cerrada', 'success');
  };

  const handleLaunched = (newInstance: Instance) => {
    setSelectedOffer(null);
    setOffersRefreshKey((k) => k + 1);
    void refreshUserAndInstances();
    setActiveTab('instances');
    showToast(
      `Instancia #${newInstance.id} lanzada (${newInstance.num_gpus}x ${newInstance.gpu_name})`,
      'success'
    );
  };

  const runningCount = instances.filter((i) => i.status === 'running').length;

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex">
      <Sidebar
        activeTab={activeTab}
        onSelectTab={setActiveTab}
        user={user}
        runningCount={runningCount}
        onOpenAuth={() => setAuthModalOpen(true)}
        onLogout={handleLogout}
      />

      <main className="flex-1 min-w-0 p-6 lg:p-8 max-w-7xl mx-auto">
        {activeTab === 'marketplace' && (
          <MarketplaceView
            onSelectOffer={(offer) => setSelectedOffer(offer)}
            refreshTrigger={offersRefreshKey}
          />
        )}

        {activeTab === 'instances' && (
          <InstancesView
            user={user}
            instances={instances}
            loading={loadingInstances}
            onRefresh={refreshUserAndInstances}
            onOpenAuth={() => setAuthModalOpen(true)}
            onNotify={showToast}
          />
        )}

        {activeTab === 'machines' && (
          <HostMachinesView
            user={user}
            onOpenAuth={() => setAuthModalOpen(true)}
            onMachineChanged={async () => {
              setOffersRefreshKey((k) => k + 1);
            }}
            onNotify={showToast}
          />
        )}

        {activeTab === 'billing' && (
          <BillingView
            user={user}
            onOpenAuth={() => setAuthModalOpen(true)}
            onCreditsUpdated={refreshUserAndInstances}
            onNotify={showToast}
          />
        )}
      </main>

      <LaunchModal
        offer={selectedOffer}
        templates={templates}
        user={user}
        onClose={() => setSelectedOffer(null)}
        onRequireAuth={() => setAuthModalOpen(true)}
        onLaunched={handleLaunched}
      />

      <AuthModal
        isOpen={authModalOpen}
        onClose={() => setAuthModalOpen(false)}
        onSuccess={handleAuthSuccess}
      />

      {toast && (
        <div
          className={`fixed bottom-5 right-5 z-50 flex items-center gap-2.5 px-4 py-3 rounded-xl border shadow-xl text-sm font-medium ${
            toast.type === 'success'
              ? 'bg-slate-900 border-emerald-500/40 text-emerald-300'
              : 'bg-slate-900 border-rose-500/40 text-rose-300'
          }`}
        >
          {toast.type === 'success' ? (
            <CheckCircle2 className="w-4 h-4 shrink-0" />
          ) : (
            <XCircle className="w-4 h-4 shrink-0" />
          )}
          <span>{toast.message}</span>
        </div>
      )}
    </div>
  );
}

export default App;
