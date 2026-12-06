import { useStore } from '../store/store';

function IntegrationCard({ title, description, enabled, onToggle, children }: {
  title: string; description: string; enabled: boolean; onToggle: (v: boolean) => void; children?: React.ReactNode;
}) {
  return (
    <div className="bg-white rounded-xl border border-gray-200 p-6">
      <div className="flex items-center justify-between mb-1">
        <h2 className="text-sm font-semibold text-gray-900">{title}</h2>
        <button
          onClick={() => onToggle(!enabled)}
          className={`relative w-11 h-6 rounded-full transition-colors cursor-pointer ${enabled ? 'bg-navy-600' : 'bg-gray-300'}`}
        >
          <span className={`absolute top-0.5 left-0.5 w-5 h-5 bg-white rounded-full shadow transition-transform ${enabled ? 'translate-x-5' : ''}`} />
        </button>
      </div>
      <p className="text-xs text-gray-400 mb-4">{description}</p>
      {enabled && children && <div className="pt-4 border-t border-gray-100 space-y-3">{children}</div>}
    </div>
  );
}

function IdField({ label, value, onChange, placeholder }: { label: string; value: string; onChange: (v: string) => void; placeholder: string }) {
  return (
    <div>
      <label className="block text-xs font-medium text-gray-500 mb-1">{label}</label>
      <input
        type="text"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder}
        className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm font-mono focus:ring-2 focus:ring-navy-500 focus:border-navy-500 outline-none"
      />
    </div>
  );
}

const SMARTSHEET_FEEDS = [
  { key: 'raide', label: 'RAIDE Report ID', placeholder: '1234567890123456' },
  { key: 'cases', label: 'Open Cases Report ID', placeholder: '1234567890123456' },
  { key: 'planTasks', label: 'Plan Tasks Report ID', placeholder: '1234567890123456' },
  { key: 'devTickets', label: 'Dev Tickets Report ID', placeholder: '1234567890123456' },
  { key: 'utilization', label: 'Utilization Sheet ID', placeholder: '1234567890123456' },
  { key: 'adHoc', label: 'Ad-Hoc Support Report ID', placeholder: '1234567890123456' },
];

export function IntegrationsScreen() {
  const { integrations, setIntegrations } = useStore();

  const updateReportId = (key: string, value: string) => {
    setIntegrations({
      smartsheet: { ...integrations.smartsheet, reportIds: { ...integrations.smartsheet.reportIds, [key]: value } },
    });
  };

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Integrations</h1>
        <p className="text-gray-500 mt-1">Configure which connectors Atlas uses. Skills for disabled integrations tell the user they're not configured.</p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <IntegrationCard
          title="Smartsheet"
          description="RAIDE logs, plan tasks, dev tickets, utilization, ad-hoc support"
          enabled={integrations.smartsheet.enabled}
          onToggle={(v) => setIntegrations({ smartsheet: { ...integrations.smartsheet, enabled: v } })}
        >
          {SMARTSHEET_FEEDS.map(({ key, label, placeholder }) => (
            <IdField
              key={key}
              label={label}
              value={integrations.smartsheet.reportIds[key] || ''}
              onChange={(v) => updateReportId(key, v)}
              placeholder={placeholder}
            />
          ))}
        </IntegrationCard>

        <div className="space-y-6">
          <IntegrationCard
            title="Microsoft 365"
            description="Outlook email and Teams messaging"
            enabled={integrations.microsoft365.outlook || integrations.microsoft365.teams}
            onToggle={(v) => setIntegrations({ microsoft365: { outlook: v, teams: v } })}
          >
            <div className="flex items-center gap-6">
              <label className="flex items-center gap-2 text-sm">
                <input type="checkbox" checked={integrations.microsoft365.outlook} onChange={(e) => setIntegrations({ microsoft365: { ...integrations.microsoft365, outlook: e.target.checked } })} className="rounded border-gray-300" />
                Outlook
              </label>
              <label className="flex items-center gap-2 text-sm">
                <input type="checkbox" checked={integrations.microsoft365.teams} onChange={(e) => setIntegrations({ microsoft365: { ...integrations.microsoft365, teams: e.target.checked } })} className="rounded border-gray-300" />
                Teams
              </label>
            </div>
          </IntegrationCard>

          <IntegrationCard
            title="Read AI"
            description="Meeting transcription and analysis"
            enabled={integrations.readAi}
            onToggle={(v) => setIntegrations({ readAi: v })}
          />

          <IntegrationCard
            title="Lucid"
            description="Diagram and flowchart integration"
            enabled={integrations.lucid}
            onToggle={(v) => setIntegrations({ lucid: v })}
          />
        </div>
      </div>
    </div>
  );
}
