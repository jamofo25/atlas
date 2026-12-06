import { useStore } from '../store/store';
import type { Screen } from '../store/types';

const NAV: { screen: Screen; label: string; icon: string }[] = [
  { screen: 'dashboard', label: 'Dashboard', icon: 'M2.25 12l8.954-8.955c.44-.439 1.152-.439 1.591 0L21.75 12M4.5 9.75v10.125c0 .621.504 1.125 1.125 1.125H9.75v-4.875c0-.621.504-1.125 1.125-1.125h2.25c.621 0 1.125.504 1.125 1.125V21h4.125c.621 0 1.125-.504 1.125-1.125V9.75M8.25 21h8.25' },
  { screen: 'brand', label: 'Brand & Identity', icon: 'M9.53 16.122a3 3 0 0 0-5.78 1.128 2.25 2.25 0 0 1-2.4 2.245 4.5 4.5 0 0 0 8.4-2.245c0-.399-.078-.78-.22-1.128Zm0 0a15.998 15.998 0 0 0 3.388-1.62m-5.043-.025a15.994 15.994 0 0 1 1.622-3.395m3.42 3.42a15.995 15.995 0 0 0 4.764-4.648l3.876-5.814a1.151 1.151 0 0 0-1.597-1.597L14.146 6.32a15.996 15.996 0 0 0-4.649 4.763m3.42 3.42a6.776 6.776 0 0 0-3.42-3.42' },
  { screen: 'team', label: 'Team', icon: 'M15 19.128a9.38 9.38 0 0 0 2.625.372 9.337 9.337 0 0 0 4.121-.952 4.125 4.125 0 0 0-7.533-2.493M15 19.128v-.003c0-1.113-.285-2.16-.786-3.07M15 19.128v.106A12.318 12.318 0 0 1 8.624 21c-2.331 0-4.512-.645-6.374-1.766l-.001-.109a6.375 6.375 0 0 1 11.964-3.07M12 6.375a3.375 3.375 0 1 1-6.75 0 3.375 3.375 0 0 1 6.75 0Zm8.25 2.25a2.625 2.625 0 1 1-5.25 0 2.625 2.625 0 0 1 5.25 0Z' },
  { screen: 'templates', label: 'Templates', icon: 'M19.5 14.25v-2.625a3.375 3.375 0 0 0-3.375-3.375h-1.5A1.125 1.125 0 0 1 13.5 7.125v-1.5a3.375 3.375 0 0 0-3.375-3.375H8.25m2.25 0H5.625c-.621 0-1.125.504-1.125 1.125v17.25c0 .621.504 1.125 1.125 1.125h12.75c.621 0 1.125-.504 1.125-1.125V11.25a9 9 0 0 0-9-9Z' },
  { screen: 'guardrails', label: 'Guardrails', icon: 'M9 12.75 11.25 15 15 9.75m-3-7.036A11.959 11.959 0 0 1 3.598 6 11.99 11.99 0 0 0 3 9.749c0 5.592 3.824 10.29 9 11.623 5.176-1.332 9-6.03 9-11.622 0-1.31-.21-2.571-.598-3.751h-.152c-3.196 0-6.1-1.248-8.25-3.285Z' },
  { screen: 'integrations', label: 'Integrations', icon: 'M13.19 8.688a4.5 4.5 0 0 1 1.242 7.244l-4.5 4.5a4.5 4.5 0 0 1-6.364-6.364l1.757-1.757m9.86-2.54a4.5 4.5 0 0 0-1.242-7.244l4.5-4.5a4.5 4.5 0 1 1 6.364 6.364l-1.757 1.757' },
  { screen: 'export', label: 'Export Bundle', icon: 'M3 16.5v2.25A2.25 2.25 0 0 0 5.25 21h13.5A2.25 2.25 0 0 0 21 18.75V16.5M16.5 12 12 16.5m0 0L7.5 12m4.5 4.5V3' },
];

function useScreenStatus(): Record<Screen, 'complete' | 'partial' | 'empty'> {
  const { brand, team, templates, integrations } = useStore();

  const brandDone = !!(brand.company && brand.short && brand.prefix.length >= 2);
  const teamDone = team.length > 0;
  const legalTemplates = templates.filter((t) =>
    ['template-sow-fixed.docx', 'template-sow-tm.docx', 'template-change-order.docx'].includes(t.filename)
  );
  const legalReviewed = legalTemplates.every((t) => t.status !== 'not-reviewed');
  const anyReviewed = templates.some((t) => t.status !== 'not-reviewed');
  const anyIntegration = integrations.smartsheet.enabled || integrations.microsoft365.outlook || integrations.microsoft365.teams || integrations.readAi || integrations.lucid;

  return {
    dashboard: brandDone && teamDone && legalReviewed ? 'complete' : (brandDone || teamDone ? 'partial' : 'empty'),
    brand: brandDone ? 'complete' : (brand.company ? 'partial' : 'empty'),
    team: teamDone ? 'complete' : 'empty',
    templates: legalReviewed ? 'complete' : (anyReviewed ? 'partial' : 'empty'),
    guardrails: 'complete',
    integrations: anyIntegration ? 'complete' : 'empty',
    export: brandDone && teamDone && legalReviewed ? 'complete' : 'empty',
  };
}

const STATUS_DOT: Record<string, string> = {
  complete: 'bg-green-400',
  partial: 'bg-amber-400',
  empty: '',
};

function SidebarContent({ onNavigate }: { onNavigate?: () => void }) {
  const { currentScreen, setScreen, brand } = useStore();
  const statuses = useScreenStatus();

  const navigate = (screen: Screen) => {
    setScreen(screen);
    onNavigate?.();
  };

  return (
    <>
      <div className="p-6 flex items-center gap-3">
        <div
          className="w-10 h-10 rounded-lg flex items-center justify-center text-white font-bold text-lg flex-shrink-0"
          style={{ background: brand.brandColor || '#1F3864' }}
        >
          {brand.short ? brand.short[0].toUpperCase() : 'A'}
        </div>
        <div className="min-w-0">
          <div className="font-semibold text-sm leading-tight truncate">{brand.short || 'Atlas'} Admin</div>
          <div className="text-xs text-navy-200 truncate">{brand.company || 'Configure your plugin'}</div>
        </div>
      </div>

      <nav className="flex-1 px-3 space-y-1">
        {NAV.map(({ screen, label, icon }, i) => {
          const status = statuses[screen];
          return (
            <div key={screen}>
              {i === 1 && <div className="text-[10px] font-semibold text-navy-400 uppercase tracking-widest px-3 pt-4 pb-1">Configure</div>}
              {i === 6 && <div className="text-[10px] font-semibold text-navy-400 uppercase tracking-widest px-3 pt-4 pb-1">Deploy</div>}
              <button
                onClick={() => navigate(screen)}
                className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                  currentScreen === screen
                    ? 'bg-white/15 text-white'
                    : 'text-navy-200 hover:bg-white/10 hover:text-white'
                }`}
              >
                <svg className="w-5 h-5 flex-shrink-0" fill="none" viewBox="0 0 24 24" strokeWidth={1.5} stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" d={icon} />
                </svg>
                <span className="flex-1 text-left">{label}</span>
                {screen !== 'dashboard' && STATUS_DOT[status] && (
                  <span className={`w-2 h-2 rounded-full ${STATUS_DOT[status]}`} />
                )}
              </button>
            </div>
          );
        })}
      </nav>

      <div className="p-4 mx-3 mb-4 bg-white/10 rounded-lg">
        <div className="text-xs text-navy-200">Bundle version</div>
        <div className="text-sm font-semibold">{useStore.getState().bundleVersion}</div>
      </div>
    </>
  );
}

export function Sidebar({ mobileOpen, onClose }: { mobileOpen: boolean; onClose: () => void }) {
  return (
    <>
      {/* Desktop sidebar */}
      <aside className="hidden md:flex w-64 min-h-screen bg-navy-700 text-white flex-col flex-shrink-0">
        <SidebarContent />
      </aside>

      {/* Mobile overlay */}
      {mobileOpen && (
        <div className="fixed inset-0 z-40 md:hidden" onClick={onClose}>
          <div className="absolute inset-0 bg-black/50" />
          <aside
            className="relative w-72 max-w-[80vw] h-full bg-navy-700 text-white flex flex-col overflow-y-auto"
            onClick={(e) => e.stopPropagation()}
          >
            <button
              onClick={onClose}
              className="absolute top-4 right-4 w-8 h-8 flex items-center justify-center rounded-lg text-navy-200 hover:text-white hover:bg-white/10"
            >
              <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" strokeWidth={2} stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
              </svg>
            </button>
            <SidebarContent onNavigate={onClose} />
          </aside>
        </div>
      )}
    </>
  );
}

export function MobileHeader({ onMenuOpen }: { onMenuOpen: () => void }) {
  const { brand, currentScreen } = useStore();

  const screenLabel = NAV.find((n) => n.screen === currentScreen)?.label ?? 'Dashboard';

  return (
    <header className="md:hidden sticky top-0 z-30 bg-navy-700 text-white flex items-center gap-3 px-4 py-3">
      <button
        onClick={onMenuOpen}
        className="w-9 h-9 flex items-center justify-center rounded-lg hover:bg-white/10"
      >
        <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" strokeWidth={2} stroke="currentColor">
          <path strokeLinecap="round" strokeLinejoin="round" d="M3.75 6.75h16.5M3.75 12h16.5m-16.5 5.25h16.5" />
        </svg>
      </button>
      <div
        className="w-7 h-7 rounded-md flex items-center justify-center text-white font-bold text-xs flex-shrink-0"
        style={{ background: brand.brandColor || '#1F3864' }}
      >
        {brand.short ? brand.short[0].toUpperCase() : 'A'}
      </div>
      <span className="text-sm font-semibold truncate">{screenLabel}</span>
    </header>
  );
}
